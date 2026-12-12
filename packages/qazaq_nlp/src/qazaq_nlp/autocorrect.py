"""Autocorrect v1: restore Kazakh letters, keep the user's style.

For a word typed without Kazakh letters we compare two stories:
- keep:   the word is right as typed (a Russian word, or a Kazakh word without special letters)
- change: the user meant a Kazakh form with special letters (`калай` meant `қалай`)

Each story is weighted by how Kazakh the previous words look (the word language prior),
so `он` stays `он` after Russian words and becomes `оң` after Kazakh ones.
We change only when the change story wins by a clear margin (`margin`, in log units).

Slang abbreviations (`крч → короче`) are never replaced, only suggested.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence

from .alphabet import has_kazakh_letters, is_cyrillic_word, match_case, skeleton
from .data import SlangEntry
from .lexicon import Lexicon
from .restore import Restorer

_SENTENCE_END = (".", "!", "?", "…")


def _common_subsequence(a: str, b: str) -> int:
    prev = [0] * (len(b) + 1)
    for ch in a:
        cur = [0]
        for j, other in enumerate(b):
            cur.append(prev[j] + 1 if ch == other else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def is_abbreviation(short: str, full: str) -> bool:
    """`крч` is short for `короче`, `блмим` for `білмеймін`; `кринж` is not short for `стыдно`.

    Same first letter, almost all letters of the short form appear in order in the full form
    (one may differ), and the last letter appears near the end of the full form.
    """
    s, f = skeleton(short), skeleton(full).replace(" ", "")
    if not s or not f or s[0] != f[0] or len(s) >= len(f):
        return False
    if _common_subsequence(s, f) < len(s) - (1 if len(s) >= 4 else 0):
        return False
    return s[-1] in f[-3:] or _common_subsequence(s, f) == len(s)


class Autocorrect:
    def __init__(
        self,
        lexicon: Lexicon,
        slang: Mapping[str, SlangEntry] | None = None,
        margin: float = 1.0,
        window: int = 3,
        use_context: bool = True,
        use_letters: bool = False,
    ) -> None:
        self.lexicon = lexicon
        self.restorer = Restorer(lexicon)
        self.slang = {
            k: v for k, v in (slang or {}).items() if not v.keep and is_abbreviation(k, v.full)
        }
        self.slang_words = set(slang or {})
        self.margin = margin
        self.window = window
        self.use_context = use_context
        self.use_letters = use_letters

    # Word language ---------------------------------------------------------------------

    def kazakh_score(self, word: str) -> float | None:
        """How Kazakh a single word looks, 0..1, or None when there is no evidence."""
        w = word.lower()
        if not is_cyrillic_word(w):
            return None
        if has_kazakh_letters(w):
            return 1.0
        p_kk = max([self.lexicon.p_kk(w), *map(self.lexicon.p_kk, self.restorer.candidates(w))])
        p_ru = self.lexicon.p_ru(w)
        if p_kk == 0 and p_ru == 0:
            return None
        return p_kk / (p_kk + p_ru)

    def kazakh_prior(self, left: Sequence[str]) -> float:
        if not self.use_context:
            return 0.5
        scores = [s for w in left[-self.window :] if (s := self.kazakh_score(w)) is not None]
        return (1 + sum(scores)) / (2 + len(scores))

    # Decisions -------------------------------------------------------------------------

    def _protected(self, word: str, left: Sequence[str]) -> bool:
        if not is_cyrillic_word(word) or has_kazakh_letters(word):
            return True
        if word.isupper() and len(word) > 1:
            return True
        if word[:1].isupper() and left and not left[-1].endswith(_SENTENCE_END):
            return True  # probably a name
        return word.lower() in self.slang_words

    def ranked(self, word: str, left: Sequence[str]) -> list[tuple[str, float]]:
        """All options for the word with log scores, best first. Includes keeping it."""
        w = word.lower()
        prior = self.kazakh_prior(left)
        p = self.lexicon
        keep = (1 - prior) * p.p_ru(w) + prior * p.p_kk(w)
        options = {w: keep}
        for cand in self.restorer.candidates(w):
            if cand != w:
                options[cand] = prior * p.p_kk(cand)
        floor = 1e-12
        return sorted(((c, math.log(s + floor)) for c, s in options.items()), key=lambda x: -x[1])

    def correct(self, word: str, left: Sequence[str]) -> str:
        if self._protected(word, left):
            return word
        ranked = self.ranked(word, left)
        best, best_score = ranked[0]
        w = word.lower()
        if best != w:
            keep_score = dict(ranked)[w]
            if best_score - keep_score >= self.margin:
                return match_case(word, best)
            return word
        if self.use_letters and len(ranked) == 1 and self.lexicon.p_ru(w) == 0:
            guess = self.restorer.by_letters(w)
            if guess != w and self.lexicon.p_kk(w) == 0:
                return match_case(word, guess)
        return word

    def suggest(self, word: str, left: Sequence[str], k: int = 3) -> list[str]:
        w = word.lower()
        p_ru = self.lexicon.p_ru
        out: list[str] = []
        if w in self.slang:
            out.append(self.slang[w].full)
        if is_cyrillic_word(w) and not has_kazakh_letters(w):
            out += [c for c, _ in self.ranked(word, left) if c != w]
            if not self.restorer.candidates(w) and w not in self.slang_words and not p_ru(w):
                guess = self.restorer.by_letters(w)
                if guess != w:
                    out.append(guess)
        unique: list[str] = []
        for s in out:
            if s.lower() not in (u.lower() for u in unique):
                unique.append(match_case(word, s))
        return unique[:k]
