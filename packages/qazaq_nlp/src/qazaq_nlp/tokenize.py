"""Split chat text into tokens that keep their exact position.

Autocorrect replaces single words inside text the user typed, so every token
keeps its start and end offset and joining the tokens gives the input back.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Kind(StrEnum):
    WORD = "word"
    NUMBER = "number"
    URL = "url"
    MENTION = "mention"  # @user
    HASHTAG = "hashtag"
    PLACEHOLDER = "placeholder"  # <NAME>, <URL> ... from the corpus anonymizer
    SPACE = "space"
    OTHER = "other"  # punctuation, emoji, symbols


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    kind: Kind
    start: int
    end: int


# Order matters: the first group that matches wins.
_PATTERN = re.compile(
    r"""
    (?P<url>(?:https?://|www\.)\S+|\b[\w.-]+\.(?:kz|ru|com|me|org|net|io)(?:/\S*)?)
  | (?P<placeholder><(?:NAME|USER|URL|PHONE|EMAIL)>)
  | (?P<mention>@\w+)
  | (?P<hashtag>\#\w+)
  | (?P<number>\d+(?:[.,:]\d+)*)
  | (?P<word>[^\W\d_]+(?:[-'’][^\W\d_]+)*)
  | (?P<space>\s+)
  | (?P<other>.)
    """,
    re.VERBOSE | re.DOTALL,
)

_KINDS = {
    "url": Kind.URL,
    "placeholder": Kind.PLACEHOLDER,
    "mention": Kind.MENTION,
    "hashtag": Kind.HASHTAG,
    "number": Kind.NUMBER,
    "word": Kind.WORD,
    "space": Kind.SPACE,
    "other": Kind.OTHER,
}


def tokenize(text: str) -> list[Token]:
    tokens = []
    for m in _PATTERN.finditer(text):
        group = m.lastgroup
        assert group is not None
        tokens.append(Token(m.group(), _KINDS[group], m.start(), m.end()))
    return tokens


def words(text: str) -> list[str]:
    return [t.text for t in tokenize(text) if t.kind is Kind.WORD]
