"""Make test pairs by rule: spoil correct sentences in a known way.

Three rules, each a function from a correct word to the word as typed:
- no_kazakh_letters: қ → к, і → и and so on
- no_kazakh_letters_chat: the same, but і → ы
- random_typo: one slip in some of the longer words
"""

from __future__ import annotations

import random
from collections.abc import Callable, Iterable

from .alphabet import is_cyrillic_word, skeleton
from .data import TypoPair
from .spell import NEIGHBOURS
from .tokenize import words

Corrupt = Callable[[str], str]


def no_kazakh_letters(word: str) -> str:
    return skeleton(word)


def no_kazakh_letters_chat(word: str) -> str:
    return skeleton(word, chat=True)


def random_typo(rng: random.Random, rate: float = 0.15, min_length: int = 4) -> Corrupt:
    """One dropped, swapped, doubled or neighbouring-key letter in `rate` of the long words."""

    def corrupt(word: str) -> str:
        if len(word) < min_length or rng.random() >= rate:
            return word
        i = rng.randrange(len(word))
        edits = [word[:i] + word[i + 1 :], word[: i + 1] + word[i:]]
        if i + 1 < len(word):
            edits.append(word[:i] + word[i + 1] + word[i] + word[i + 2 :])
        if near := sorted(NEIGHBOURS.get(word[i], ())):
            edits.append(word[:i] + rng.choice(near) + word[i + 1 :])
        return rng.choice([edit for edit in edits if edit != word])

    return corrupt


def make_pairs(sentences: Iterable[str], corrupt: Corrupt, window: int = 3) -> list[TypoPair]:
    """One pair per Cyrillic word. The context is what was typed: up to `window` words before."""
    pairs = []
    for sentence in sentences:
        correct = [w for w in words(sentence.lower()) if is_cyrillic_word(w)]
        typed = [corrupt(w) for w in correct]
        for i, (was_typed, right) in enumerate(zip(typed, correct, strict=True)):
            context = " ".join(typed[max(0, i - window) : i + 1])
            pairs.append(TypoPair(was_typed, right, False, context))
    return pairs
