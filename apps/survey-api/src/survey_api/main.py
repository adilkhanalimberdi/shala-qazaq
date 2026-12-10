from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import antispam
from .config import Settings, load_settings
from .db import Database, DbError, Prompt
from .ratelimit import SlidingWindowLimiter
from .security import (
    bearer_token,
    client_ip,
    keyed_hash,
    make_session_token,
    platform_from_user_agent,
    text_hash,
    verify_session_token,
)
from .spool import Spool
from .turnstile import TurnstileVerifier, Verifier

log = logging.getLogger("survey_api")

MAX_BODY_BYTES = 8 * 1024
UUID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"

_STATUS = {
    "invalid_request": 400,
    "session_expired": 401,
    "turnstile_failed": 403,
    "no_prompt": 404,
    "already_answered": 409,
    "payload_too_large": 413,
    "unsupported_media_type": 415,
    "too_short": 422,
    "too_long": 422,
    "consent_required": 422,
    "rate_limited": 429,
    "server_error": 500,
    "unavailable": 503,
}


class ApiError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def error_response(code: str) -> JSONResponse:
    return JSONResponse({"error": code}, status_code=_STATUS.get(code, 400))


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=4000)


class StartSessionIn(Strict):
    turnstile_token: Annotated[str, Field(min_length=1, max_length=2048)]
    consent: bool
    consent_version: Annotated[str, Field(min_length=1, max_length=32)]
    ui_lang: Literal["kk", "ru"]
    kk_layout: Literal["yes", "no", "unsure"]
    device_id: Annotated[str, Field(pattern=UUID_PATTERN)]
    website: Annotated[str, Field(max_length=200)] = ""


class NextPromptIn(Strict):
    kind: Literal["explain", "rewrite"]


class ResponseIn(Strict):
    prompt_id: Annotated[int, Field(ge=1, le=2_000_000_000)]
    text: Annotated[str, Field(min_length=1, max_length=2000)]
    ms_elapsed: Annotated[int, Field(ge=0, le=86_400_000)]
    keystrokes: Annotated[int, Field(ge=0, le=100_000)]
    pasted: bool
    website: Annotated[str, Field(max_length=200)] = ""


class PromptOut(BaseModel):
    id: int
    kind: str
    text_kk: str
    text_ru: str
    target: str | None

    @classmethod
    def of(cls, p: Prompt) -> PromptOut:
        return cls(id=p.id, kind=p.kind, text_kk=p.text_kk, text_ru=p.text_ru, target=p.target)


def create_app(
    settings: Settings | None = None,
    db: Database | None = None,
    verifier: Verifier | None = None,
    spool: Spool | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    spool = spool or Spool(settings.spool_dir)
    db = db or Database(settings.database_url)
    request_limiter = SlidingWindowLimiter(limit=60, window_seconds=60)
    session_limiter = SlidingWindowLimiter(limit=8, window_seconds=60)
    state: dict[str, object] = {}

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await db.open()
        client: httpx.AsyncClient | None = None
        if verifier is None:
            client = httpx.AsyncClient(follow_redirects=False, trust_env=False)
            state["verifier"] = TurnstileVerifier(
                settings.turnstile_secret, settings.turnstile_hostnames, client
            )
        else:
            state["verifier"] = verifier
        try:
            yield
        finally:
            if client is not None:
                await client.aclose()
            await db.close()

    app = FastAPI(
        title="shala-qazaq survey API",
        lifespan=lifespan,
        docs_url="/api/docs" if settings.is_dev else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.is_dev else None,
    )

    def ip_hash_of(request: Request) -> str:
        return keyed_hash(settings.hash_salt, "ip:" + client_ip(request, settings.trust_proxy))

    @app.middleware("http")
    async def guard(request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.method == "POST":
            ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if ctype != "application/json":
                return error_response("unsupported_media_type")
            length = request.headers.get("content-length")
            if length is None or not length.isdigit() or int(length) > MAX_BODY_BYTES:
                return error_response("payload_too_large")
        path = request.url.path
        limited = path.startswith("/api/") and path != "/api/health"
        if limited and not request_limiter.allow(ip_hash_of(request)):
            return error_response("rate_limited")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.code)

    @app.exception_handler(DbError)
    async def _db_error(_: Request, exc: DbError) -> JSONResponse:
        return error_response(exc.code)

    @app.exception_handler(antispam.TextRuleError)
    async def _text_error(_: Request, exc: antispam.TextRuleError) -> JSONResponse:
        return error_response(exc.code)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        # Never echo the submitted values back.
        return error_response("invalid_request")

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return JSONResponse({"error": "not_found"}, status_code=404)
        if exc.status_code == 405:
            return JSONResponse({"error": "method_not_allowed"}, status_code=405)
        return error_response("invalid_request")

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.error("unhandled error: %s", type(exc).__name__)
        return error_response("server_error")

    def session_from(request: Request):  # type: ignore[no-untyped-def]
        session_id = verify_session_token(settings.secret_key, bearer_token(request))
        if session_id is None:
            raise ApiError("session_expired")
        return session_id

    @app.get("/api/health")
    async def health() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/api/config")
    async def config() -> dict[str, object]:
        return {
            "turnstile_site_key": settings.turnstile_site_key,
            "consent_version": settings.consent_version,
            "limits": antispam.LIMITS,
        }

    @app.post("/api/sessions")
    async def start_session(body: StartSessionIn, request: Request) -> dict[str, object]:
        ip = client_ip(request, settings.trust_proxy)
        ip_hash = keyed_hash(settings.hash_salt, "ip:" + ip)
        if not session_limiter.allow(ip_hash):
            raise ApiError("rate_limited")
        if not body.consent:
            raise ApiError("consent_required")
        if body.consent_version != settings.consent_version:
            raise ApiError("invalid_request")

        check = state["verifier"]
        assert callable(check)
        if not await check(body.turnstile_token, ip):
            raise ApiError("turnstile_failed")

        flags = ["honeypot"] if body.website else []
        session_id = await db.start_session(
            consent_version=body.consent_version,
            ui_lang=body.ui_lang,
            kk_layout=body.kk_layout,
            platform=platform_from_user_agent(request.headers.get("user-agent", "")),
            device_hash=keyed_hash(settings.hash_salt, "device:" + body.device_id),
            ip_hash=ip_hash,
            status="suspect" if flags else "ok",
            flags=flags,
        )
        prompts = [
            PromptOut.of(await db.assign_prompt(session_id, "explain")),
            PromptOut.of(await db.assign_prompt(session_id, "rewrite")),
        ]
        return {
            "session_token": make_session_token(settings.secret_key, session_id),
            "prompts": [p.model_dump() for p in prompts],
        }

    @app.post("/api/sessions/next")
    async def next_prompt(body: NextPromptIn, request: Request) -> dict[str, object]:
        session_id = session_from(request)
        prompt = await db.assign_prompt(session_id, body.kind)
        return {"prompt": PromptOut.of(prompt).model_dump()}

    @app.post("/api/responses")
    async def submit(body: ResponseIn, request: Request) -> dict[str, bool]:
        session_id = session_from(request)
        prompt = await db.assigned_prompt(session_id, body.prompt_id)
        if prompt is None:
            raise ApiError("invalid_request")

        text = antispam.clean_text(body.text)
        antispam.check_rules(text, prompt.kind)
        verdict = antispam.analyze(
            text,
            kind=prompt.kind,
            prompt_texts=(prompt.text_kk, prompt.text_ru),
            target=prompt.target,
            ms_elapsed=body.ms_elapsed,
            keystrokes=body.keystrokes,
            pasted=body.pasted,
            honeypot=bool(body.website),
        )
        record = {
            "session_id": session_id,
            "prompt_id": prompt.id,
            "text": text,
            "text_hash": text_hash(text),
            "ms_elapsed": body.ms_elapsed,
            "keystrokes": body.keystrokes,
            "pasted": body.pasted,
            "status": verdict.status,
            "flags": list(verdict.flags),
        }
        try:
            await db.submit_response(**record)  # type: ignore[arg-type]
        except DbError as exc:
            if exc.code != "unavailable" or not spool.enabled:
                raise
            spool.write({**record, "session_id": str(session_id)})
            log.warning("database unavailable, answer spooled")
        # Same answer whatever the verdict: no signal for anyone probing the filters.
        return {"ok": True}

    return app
