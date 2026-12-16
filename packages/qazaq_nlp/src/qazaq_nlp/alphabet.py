"""Kazakh Cyrillic letters and the "skeleton" of a word.

People who type without a Kazakh layout drop the Kazakh-only letters:
қ becomes к, ң becomes н, і becomes и (or ы in chat). The skeleton is the word
with every Kazakh-only letter replaced by the letter people type instead.
Words that look the same after this are the candidates we choose between.
"""

from __future__ import annotations

KAZAKH_ONLY = "әғқңөұүһі"

# What a Kazakh-only letter turns into on a Russian keyboard.
STRIP = str.maketrans(
    {
        "ә": "а",
        "ғ": "г",
        "қ": "к",
        "ң": "н",
        "ө": "о",
        "ұ": "у",
        "ү": "у",
        "һ": "х",
        "і": "и",
    }
)

# In chat, і is often typed as ы (the key next to it), not и.
STRIP_CHAT = {**STRIP, ord("і"): "ы"}

CYRILLIC = set("абвгдеёжзийклмнопрстуфхцчшщъыьэюя" + KAZAKH_ONLY)


def skeleton(word: str, chat: bool = False) -> str:
    """Lowercase word with Kazakh-only letters replaced (і → и, or ы when chat=True)."""
    return word.lower().translate(STRIP_CHAT if chat else STRIP)


def has_kazakh_letters(word: str) -> bool:
    return any(ch in KAZAKH_ONLY for ch in word.lower())


def is_cyrillic_word(word: str) -> bool:
    """True when every letter is Cyrillic (Russian or Kazakh). Hyphens are allowed."""
    letters = [ch for ch in word.lower() if ch.isalpha()]
    return bool(letters) and all(ch in CYRILLIC for ch in letters)


def match_case(source: str, target: str) -> str:
    """Give `target` the letter case of `source`: калай → қалай, Калай → Қалай, КАЛАЙ → ҚАЛАЙ."""
    if source.isupper() and len(source) > 1:
        return target.upper()
    if source[:1].isupper():
        return target[:1].upper() + target[1:]
    return target
