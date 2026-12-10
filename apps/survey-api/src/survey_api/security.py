from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import time
import uuid

from starlette.requests import Request

TOKEN_MAX_AGE_SECONDS = 3 * 60 * 60


def keyed_hash(salt: bytes, value: str) -> str:
    """HMAC-SHA256 hex digest. Used for IPs and device ids, never stored raw."""
    return hmac.new(salt, value.encode(), hashlib.sha256).hexdigest()


def text_hash(text: str) -> str:
    normalized = " ".join(text.lower().split())
    return hashlib.sha256(normalized.encode()).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def make_session_token(secret: bytes, session_id: uuid.UUID, now: int | None = None) -> str:
    issued = int(time.time()) if now is None else now
    payload = f"{session_id}.{issued}"
    mac = hmac.new(secret, payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{_b64(mac)}"


def verify_session_token(
    secret: bytes, token: str, now: int | None = None, max_age: int = TOKEN_MAX_AGE_SECONDS
) -> uuid.UUID | None:
    if not token or len(token) > 200:
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    sid, issued_raw, mac = parts
    expected = _b64(hmac.new(secret, f"{sid}.{issued_raw}".encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, mac):
        return None
    try:
        issued = int(issued_raw)
        session_id = uuid.UUID(sid)
    except ValueError:
        return None
    current = int(time.time()) if now is None else now
    if issued > current + 60 or current - issued > max_age:
        return None
    return session_id


def bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return value.strip()


def client_ip(request: Request, trust_proxy: bool) -> str:
    """X-Real-IP is only honoured when the API sits behind our own Caddy,
    which overwrites it. The API port is never published to the internet."""
    if trust_proxy:
        candidate = request.headers.get("x-real-ip", "").strip()
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            pass
    return request.client.host if request.client else "0.0.0.0"  # noqa: S104


def platform_from_user_agent(user_agent: str) -> str:
    if not user_agent:
        return "unknown"
    ua = user_agent.lower()
    if any(m in ua for m in ("mobi", "android", "iphone", "ipad")):
        return "mobile"
    return "desktop"
