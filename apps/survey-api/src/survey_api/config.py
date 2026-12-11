from __future__ import annotations

import os
from dataclasses import dataclass

# Cloudflare's documented always-pass test keys. Only accepted in dev.
TURNSTILE_TEST_SECRET = "1x0000000000000000000000000000000AA"  # noqa: S105
TURNSTILE_TEST_SITE_KEY = "1x00000000000000000000AA"


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    env: str
    database_url: str
    secret_key: bytes
    hash_salt: bytes
    turnstile_secret: str
    turnstile_site_key: str
    turnstile_hostnames: tuple[str, ...]
    trust_proxy: bool
    consent_version: str
    spool_dir: str | None = None

    @property
    def is_dev(self) -> bool:
        return self.env == "dev"


def _require(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ConfigError(f"missing required environment variable {name}")
    return value


def load_settings() -> Settings:
    env = os.environ.get("SURVEY_ENV", "prod").strip()
    if env not in {"dev", "prod"}:
        raise ConfigError("SURVEY_ENV must be 'dev' or 'prod'")

    secret_key = _require("SURVEY_SECRET_KEY")
    hash_salt = _require("SURVEY_HASH_SALT")
    if len(secret_key) < 32 or len(hash_salt) < 32:
        raise ConfigError("SURVEY_SECRET_KEY and SURVEY_HASH_SALT need at least 32 characters")
    if secret_key == hash_salt:
        raise ConfigError("SURVEY_SECRET_KEY and SURVEY_HASH_SALT must differ")

    turnstile_secret = _require("TURNSTILE_SECRET_KEY")
    turnstile_site_key = _require("TURNSTILE_SITE_KEY")
    if env == "prod" and (
        turnstile_secret == TURNSTILE_TEST_SECRET or turnstile_site_key == TURNSTILE_TEST_SITE_KEY
    ):
        raise ConfigError("Turnstile test keys are not allowed in prod")

    hostnames = tuple(
        h.strip().lower() for h in os.environ.get("TURNSTILE_HOSTNAMES", "").split(",") if h.strip()
    )
    if env == "prod" and not hostnames:
        raise ConfigError("TURNSTILE_HOSTNAMES is required in prod")

    return Settings(
        env=env,
        database_url=_require("SURVEY_DATABASE_URL"),
        secret_key=secret_key.encode(),
        hash_salt=hash_salt.encode(),
        turnstile_secret=turnstile_secret,
        turnstile_site_key=turnstile_site_key,
        turnstile_hostnames=hostnames,
        trust_proxy=os.environ.get("SURVEY_TRUST_PROXY", "0") == "1",
        consent_version=os.environ.get("SURVEY_CONSENT_VERSION", "2026-12-v2").strip(),
        spool_dir=os.environ.get("SURVEY_SPOOL_DIR", "").strip() or None,
    )
