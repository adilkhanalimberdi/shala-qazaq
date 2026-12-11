"""Server-side checks on submitted text.

Two outcomes:
- TextRuleError: the text breaks a visible rule (too short, too long).
  The UI shows the same rule, so honest users never hit this.
- Verdict: the text is stored either way. Junk is marked `suspect`
  silently, so people trying to game the form get no signal to adapt to.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

LIMITS = {
    "explain": {"min_words": 10, "max_chars": 800},
    "rewrite": {"min_words": 2, "max_chars": 300},
}

# Flags that make a response suspect. Others are kept as information.
SUSPECT_FLAGS = frozenset(
    {
        "pasted",
        "honeypot",
        "too_fast",
        "repeated_chars",
        "low_diversity",
        "few_letters",
        "long_token",
        "copied_prompt",
        "keyboard_mash",
    }
)

_WORD_RE = re.compile(r"[^\W\d_]+(?:[-'][^\W\d_]+)*", re.UNICODE)
_REPEAT_RE = re.compile(r"(.)\1{5,}", re.DOTALL)
_MULTI_NL_RE = re.compile(r"\n{3,}")
_CYRILLIC_RE = re.compile(r"[а-яёәғқңөұүһі]", re.IGNORECASE)
_LATIN_RE = re.compile(r"[a-z]", re.IGNORECASE)

_KEY_ROWS = (
    "йцукенгшщзхъ",
    "фывапролджэ",
    "ячсмитьбю",
    "qwertyuiop",
    "asdfghjkl",
    "zxcvbnm",
)
_ADJACENT = {frozenset((row[i], row[i + 1])) for row in _KEY_ROWS for i in range(len(row) - 1)}


class TextRuleError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Verdict:
    status: str
    flags: tuple[str, ...]


def clean_text(raw: str) -> str:
    """Normalize line endings and drop control/format characters.
    Spelling, slang and letters stay exactly as typed: that is the data."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(
        ch for ch in text if ch == "\n" or unicodedata.category(ch) not in {"Cc", "Cf", "Cs", "Co"}
    )
    text = _MULTI_NL_RE.sub("\n\n", text)
    return unicodedata.normalize("NFC", text.strip())


def words(text: str) -> list[str]:
    return _WORD_RE.findall(text.lower())


def distinct_words(text: str) -> int:
    """Distinct words of 2+ letters. The visible minimum counts these, so
    "а а а а а а а а а а" is one word, not ten."""
    return len({w for w in words(text) if len(w) >= 2})


def check_rules(text: str, kind: str) -> None:
    limits = LIMITS[kind]
    if len(text) > limits["max_chars"]:
        raise TextRuleError("too_long")
    if distinct_words(text) < limits["min_words"]:
        raise TextRuleError("too_short")


def _keyboard_mash_share(text: str) -> tuple[float, int]:
    letters = [c for c in text.lower() if c.isalpha()]
    pairs = [frozenset(p) for p in zip(letters, letters[1:], strict=False) if p[0] != p[1]]
    if not pairs:
        return 0.0, 0
    adjacent = sum(1 for p in pairs if p in _ADJACENT)
    return adjacent / len(pairs), len(pairs)


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, " ".join(a.lower().split()), " ".join(b.lower().split())).ratio()


def analyze(
    text: str,
    *,
    kind: str,
    prompt_texts: tuple[str, ...],
    target: str | None,
    ms_elapsed: int,
    keystrokes: int,
    pasted: bool,
    honeypot: bool,
) -> Verdict:
    flags: set[str] = set()
    length = len(text)
    tokens = words(text)

    if pasted:
        flags.add("pasted")
    if honeypot:
        flags.add("honeypot")

    if length >= 20 and ms_elapsed > 0 and length / (ms_elapsed / 1000) > 15:
        flags.add("too_fast")
    if length >= 20 and ms_elapsed == 0:
        flags.add("too_fast")
    if length >= 20 and keystrokes < 0.3 * length:
        flags.add("low_keystrokes")

    if _REPEAT_RE.search(text):
        flags.add("repeated_chars")
    if len(tokens) >= 6 and len(set(tokens)) / len(tokens) < 0.4:
        flags.add("low_diversity")
    if any(len(t) > 30 for t in tokens):
        flags.add("long_token")

    non_space = [c for c in text if not c.isspace()]
    letters = [c for c in non_space if c.isalpha()]
    if non_space and len(letters) / len(non_space) < 0.6:
        flags.add("few_letters")

    share, pairs = _keyboard_mash_share(text)
    if pairs >= 12 and share > 0.45:
        flags.add("keyboard_mash")

    if len(_LATIN_RE.findall(text)) > len(_CYRILLIC_RE.findall(text)):
        flags.add("latin_script")

    if kind == "explain" and any(_similar(text, p) > 0.8 for p in prompt_texts):
        flags.add("copied_prompt")
    if kind == "rewrite" and target is not None and _similar(text, target) == 1.0:
        flags.add("same_as_target")

    status = "suspect" if flags & SUSPECT_FLAGS else "ok"
    return Verdict(status=status, flags=tuple(sorted(flags)))
