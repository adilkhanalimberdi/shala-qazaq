"""Remove what identifies a person from a collected message, in the corpus format.

The text itself is not corrected: typos and slang are the data.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from collections.abc import Iterable
from pathlib import Path

# Order matters: an e-mail address contains both a domain and an @.
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+\.(?:kz|ru|com|me|org|net|io|be)/\S*")
_MENTION = re.compile(r"@[\w-]+(?:\.[\w-]+)*")
_PHONE = re.compile(r"(?<!\w)\+?\d[\d\s()-]{8,}\d(?!\w)")


def name_pattern(names: Iterable[str]) -> re.Pattern[str] | None:
    """Matches a name at the start of a word together with its ending (-ға, -дың)."""
    escaped = sorted((re.escape(n) for n in names), key=len, reverse=True)
    if not escaped:
        return None
    return re.compile(rf"(?<![<\w])(?:{'|'.join(escaped)})\w*", re.IGNORECASE)


def anonymize(text: str, names: re.Pattern[str] | None = None) -> str:
    """The same rules as the team's parsing notebook, so both sources look alike."""
    text = _EMAIL.sub("<EMAIL>", text)
    text = _URL.sub("<URL>", text)
    text = _MENTION.sub("<USER>", text)
    text = _PHONE.sub(_phone, text)
    if names:
        text = names.sub("<NAME>", text)
    return " ".join(text.split())


def _phone(match: re.Match[str]) -> str:
    # Ten digits or more: shorter runs are prices, scores and years.
    return "<PHONE>" if sum(c.isdigit() for c in match[0]) >= 10 else match[0]


def hash_id(value: str, salt: bytes) -> str:
    return hmac.new(salt, value.encode(), hashlib.sha256).hexdigest()[:10]


def load_salt(path: Path) -> bytes:
    """The secret that keeps ids from being traced back. Made once, never shared through git."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32), encoding="ascii")
    return path.read_text(encoding="ascii").strip().encode()
