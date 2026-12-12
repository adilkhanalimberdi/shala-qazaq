"""Rules for words autocorrect must not touch.

A wrong change annoys more than a missed one, so anything that is probably
a name, a link, Latin text or already typed with Kazakh letters is left alone.
"""

from __future__ import annotations

from collections.abc import Sequence

from .alphabet import has_kazakh_letters, is_cyrillic_word
from .tokenize import Kind, Token

_SENTENCE_END = {".", "!", "?", "…", "\n"}


def is_sentence_start(tokens: Sequence[Token], i: int) -> bool:
    """True when token i is the first word of the text or comes right after . ! ? or a newline."""
    for prev in reversed(tokens[:i]):
        if prev.kind is Kind.SPACE:
            if "\n" in prev.text:
                return True
            continue
        if prev.kind is Kind.WORD:
            return False
        if prev.text in _SENTENCE_END:
            return True
        # Other punctuation (comma, emoji, quote) does not start a sentence.
        if prev.kind is Kind.OTHER:
            continue
        return False
    return True


def leave_alone(tokens: Sequence[Token], i: int) -> str | None:
    """Return the reason token i must not be changed, or None when it may be corrected."""
    tok = tokens[i]
    if tok.kind is not Kind.WORD:
        return "not_a_word"
    if not is_cyrillic_word(tok.text):
        return "not_cyrillic"
    if has_kazakh_letters(tok.text):
        return "has_kazakh_letters"
    if tok.text.isupper() and len(tok.text) > 1:
        return "all_caps"
    if tok.text[:1].isupper() and not is_sentence_start(tokens, i):
        return "probably_name"
    return None
