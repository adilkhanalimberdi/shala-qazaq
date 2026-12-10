import uuid

from starlette.requests import Request

from survey_api.security import (
    client_ip,
    keyed_hash,
    make_session_token,
    platform_from_user_agent,
    verify_session_token,
)

SECRET = b"k" * 40


def test_token_round_trip() -> None:
    sid = uuid.uuid4()
    token = make_session_token(SECRET, sid, now=1_000_000)
    assert verify_session_token(SECRET, token, now=1_000_100) == sid


def test_token_rejects_tampering_and_other_keys() -> None:
    sid = uuid.uuid4()
    token = make_session_token(SECRET, sid, now=1_000_000)
    other = str(uuid.uuid4())
    forged = other + token[len(str(sid)) :]
    assert verify_session_token(SECRET, forged, now=1_000_100) is None
    assert verify_session_token(b"x" * 40, token, now=1_000_100) is None
    assert verify_session_token(SECRET, "garbage", now=1_000_100) is None
    assert verify_session_token(SECRET, "", now=1_000_100) is None


def test_token_expires() -> None:
    token = make_session_token(SECRET, uuid.uuid4(), now=1_000_000)
    assert verify_session_token(SECRET, token, now=1_000_000 + 3 * 3600 + 1) is None


def _request(headers: dict[str, str], host: str = "10.0.0.5") -> Request:
    return Request(
        {
            "type": "http",
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": (host, 1234),
        }
    )


def test_client_ip_ignores_header_unless_trusted() -> None:
    req = _request({"X-Real-IP": "203.0.113.9"})
    assert client_ip(req, trust_proxy=False) == "10.0.0.5"
    assert client_ip(req, trust_proxy=True) == "203.0.113.9"
    assert client_ip(_request({"X-Real-IP": "not-an-ip"}), trust_proxy=True) == "10.0.0.5"


def test_hash_is_keyed() -> None:
    assert keyed_hash(b"a" * 40, "ip:1.1.1.1") != keyed_hash(b"b" * 40, "ip:1.1.1.1")
    assert len(keyed_hash(b"a" * 40, "x")) == 64


def test_platform() -> None:
    assert platform_from_user_agent("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)") == "mobile"
    assert platform_from_user_agent("Mozilla/5.0 (Windows NT 10.0; Win64; x64)") == "desktop"
    assert platform_from_user_agent("") == "unknown"
