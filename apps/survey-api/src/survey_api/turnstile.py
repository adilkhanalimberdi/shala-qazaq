from __future__ import annotations

import logging
import uuid
from typing import Protocol

import httpx

log = logging.getLogger(__name__)

# The only outbound URL the API ever calls. Fixed, never built from input (no SSRF).
SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
EXPECTED_ACTION = "start"


class Verifier(Protocol):
    async def __call__(self, token: str, remote_ip: str) -> bool: ...


class TurnstileVerifier:
    def __init__(self, secret: str, hostnames: tuple[str, ...], client: httpx.AsyncClient) -> None:
        self._secret = secret
        self._hostnames = hostnames
        self._client = client

    async def __call__(self, token: str, remote_ip: str) -> bool:
        if not token or len(token) > 2048:
            return False
        try:
            resp = await self._client.post(
                SITEVERIFY_URL,
                data={
                    "secret": self._secret,
                    "response": token,
                    "remoteip": remote_ip,
                    "idempotency_key": str(uuid.uuid4()),
                },
                timeout=5.0,
            )
            resp.raise_for_status()
            body = resp.json()
        except (httpx.HTTPError, ValueError):
            log.warning("turnstile verification request failed")
            return False  # fail closed

        if body.get("success") is not True:
            return False
        if self._hostnames and str(body.get("hostname", "")).lower() not in self._hostnames:
            return False
        action = body.get("action")
        return not (action and action != EXPECTED_ACTION)
