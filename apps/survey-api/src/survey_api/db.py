"""Database access. Every call goes through one of the api.* functions;
all values are bound parameters, never formatted into SQL."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import psycopg
from psycopg_pool import AsyncConnectionPool, PoolTimeout

_SQLSTATE_TO_CODE = {
    "RL429": "rate_limited",
    "NA400": "invalid_request",
    "EX401": "session_expired",
    "DU409": "already_answered",
    "NP404": "no_prompt",
}


class DbError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Prompt:
    id: int
    kind: str
    text_kk: str
    text_ru: str
    target: str | None


def _translate(exc: Exception) -> Exception:
    if isinstance(exc, (psycopg.OperationalError, PoolTimeout)):
        return DbError("unavailable")
    if isinstance(exc, psycopg.Error):
        code = _SQLSTATE_TO_CODE.get(exc.sqlstate or "")
        if code:
            return DbError(code)
    return exc


class Database:
    def __init__(self, dsn: str) -> None:
        # prepare_threshold=None: works through Neon's PgBouncer (transaction mode).
        self.pool = AsyncConnectionPool(
            dsn,
            min_size=1,
            max_size=5,
            open=False,
            kwargs={"autocommit": True, "prepare_threshold": None},
            timeout=10,
        )

    async def open(self) -> None:
        await self.pool.open(wait=False)

    async def close(self) -> None:
        await self.pool.close()

    async def start_session(
        self,
        *,
        consent_version: str,
        ui_lang: str,
        kk_layout: str,
        platform: str,
        device_hash: str,
        ip_hash: str,
        status: str,
        flags: list[str],
    ) -> uuid.UUID:
        try:
            async with self.pool.connection() as conn:
                cur = await conn.execute(
                    "select api.start_session(%s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        consent_version,
                        ui_lang,
                        kk_layout,
                        platform,
                        device_hash,
                        ip_hash,
                        status,
                        flags,
                    ),
                )
                row = await cur.fetchone()
        except (psycopg.Error, PoolTimeout) as exc:
            raise _translate(exc) from None
        assert row is not None
        return row[0]

    async def assign_prompt(self, session_id: uuid.UUID, kind: str) -> Prompt:
        try:
            async with self.pool.connection() as conn:
                cur = await conn.execute(
                    "select id, kind, text_kk, text_ru, target from api.assign_prompt(%s, %s)",
                    (session_id, kind),
                )
                row = await cur.fetchone()
        except (psycopg.Error, PoolTimeout) as exc:
            raise _translate(exc) from None
        assert row is not None
        return Prompt(*row)

    async def assigned_prompt(self, session_id: uuid.UUID, prompt_id: int) -> Prompt | None:
        try:
            async with self.pool.connection() as conn:
                cur = await conn.execute(
                    "select id, kind, text_kk, text_ru, target from api.assigned_prompt(%s, %s)",
                    (session_id, prompt_id),
                )
                row = await cur.fetchone()
        except (psycopg.Error, PoolTimeout) as exc:
            raise _translate(exc) from None
        return Prompt(*row) if row else None

    async def submit_response(
        self,
        *,
        session_id: uuid.UUID,
        prompt_id: int,
        text: str,
        text_hash: str,
        ms_elapsed: int,
        keystrokes: int,
        pasted: bool,
        status: str,
        flags: list[str],
    ) -> None:
        try:
            async with self.pool.connection() as conn:
                await conn.execute(
                    "select api.submit_response(%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        session_id,
                        prompt_id,
                        text,
                        text_hash,
                        ms_elapsed,
                        keystrokes,
                        pasted,
                        status,
                        flags,
                    ),
                )
        except (psycopg.Error, PoolTimeout) as exc:
            raise _translate(exc) from None
