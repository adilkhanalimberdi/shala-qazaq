"""Database tests need a disposable Postgres where they may drop and recreate
the survey schema. Point TEST_ADMIN_DATABASE_URL at it (never at Neon prod):

    TEST_ADMIN_DATABASE_URL=postgresql://owner:pw@127.0.0.1:5433/survey_test uv run pytest
"""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncIterator
from urllib.parse import quote, urlsplit, urlunsplit

import httpx
import psycopg
import pytest

from survey_api import manage
from survey_api.config import TURNSTILE_TEST_SECRET, TURNSTILE_TEST_SITE_KEY, Settings
from survey_api.db import Database
from survey_api.main import create_app

ADMIN_URL = os.environ.get("TEST_ADMIN_DATABASE_URL", "")
API_PASSWORD = "test-api-password-" + uuid.uuid4().hex

needs_db = pytest.mark.skipif(not ADMIN_URL, reason="TEST_ADMIN_DATABASE_URL not set")


def api_url() -> str:
    parts = urlsplit(ADMIN_URL)
    port = f":{parts.port}" if parts.port else ""
    netloc = f"survey_api:{quote(API_PASSWORD, safe='')}@{parts.hostname}{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, ""))


@pytest.fixture(scope="session")
def fresh_db() -> str:
    if not ADMIN_URL:
        pytest.skip("TEST_ADMIN_DATABASE_URL not set")
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute("drop schema if exists survey cascade")
        conn.execute("drop schema if exists api cascade")
        conn.execute("drop table if exists public.schema_migrations")
    with psycopg.connect(ADMIN_URL) as conn:
        manage.migrate(conn)
        manage.ensure_api_role(conn, API_PASSWORD)
        manage.sync_prompts(conn)
    return api_url()


def make_settings(database_url: str = "postgresql://unused") -> Settings:
    return Settings(
        env="dev",
        database_url=database_url,
        secret_key=b"s" * 40,
        hash_salt=b"h" * 40,
        turnstile_secret=TURNSTILE_TEST_SECRET,
        turnstile_site_key=TURNSTILE_TEST_SITE_KEY,
        turnstile_hostnames=(),
        trust_proxy=False,
        consent_version="test-v1",
    )


class FakeVerifier:
    def __init__(self, ok: bool = True) -> None:
        self.ok = ok
        self.calls = 0

    async def __call__(self, token: str, remote_ip: str) -> bool:
        self.calls += 1
        return self.ok


@pytest.fixture
def verifier() -> FakeVerifier:
    return FakeVerifier()


@pytest.fixture
async def client(fresh_db: str, verifier: FakeVerifier) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(make_settings(fresh_db), Database(fresh_db), verifier)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


def start_body(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "turnstile_token": "XXXX.DUMMY.TOKEN",
        "consent": True,
        "consent_version": "test-v1",
        "ui_lang": "kk",
        "kk_layout": "yes",
        "device_id": str(uuid.uuid4()),
    }
    body.update(overrides)
    return body
