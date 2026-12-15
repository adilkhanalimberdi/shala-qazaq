"""Restore Kazakh letters in word forms no list contains, as stem + ending.

Kazakh builds words by adding endings (`бала-лар-ым-нан`), so a word list never has every form.
When a whole word is unknown, we cut it into a known stem and a known ending chain:

    мектебимизден  ->  мектеб + имизден  ->  мектебімізден

The endings are not written by hand. They are the tails that turn one known word into another
(`қала` -> `қалаға` gives the ending `ға`); an ending is kept when many stems take it. Vowel
harmony rejects impossible joins: back vowels (а о ұ ы) and front vowels (ә ө ү і е) do not mix.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Mapping

from .alphabet import KAZAKH_ONLY, has_kazakh_letters, skeleton

MIN_STEM = 3
MAX_ENDING = 9
MIN_WORD = 5
_BACK = set("аоұы")
_FRONT = set("әөүіе")


def harmonious(stem: str, ending: str) -> bool:
    """The ending's vowels are of the same kind as the last vowel of the stem."""
    last = next((ch for ch in reversed(stem) if ch in _BACK or ch in _FRONT), None)
    if last is None:
        return True
    other = _FRONT if last in _BACK else _BACK
    return not any(ch in other for ch in ending)


class SuffixRestorer:
    def __init__(
        self,
        forms: Mapping[str, int],
        min_stem_count: int = 3,
        min_stems_per_ending: int = 20,
        stem_bonus: float = 2.0,
    ) -> None:
        """`forms`: correct word forms with counts. `stem_bonus`: how much one more letter of
        stem is preferred over one more letter of ending, in log units."""
        self.stem_bonus = stem_bonus
        self.stems = {w: n for w, n in forms.items() if n >= min_stem_count and len(w) >= MIN_STEM}
        taken: Counter[str] = Counter()
        for word in self.stems:
            for cut in range(max(MIN_STEM, len(word) - MAX_ENDING), len(word)):
                if word[:cut] in self.stems:
                    taken[word[cut:]] += 1
        # spelling as typed without Kazakh letters -> correct spellings
        self.stem_table: dict[str, list[str]] = defaultdict(list)
        for stem in self.stems:
            for typed in {skeleton(stem), skeleton(stem, chat=True)}:
                self.stem_table[typed].append(stem)
        self.ending_table: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for ending, stems in taken.items():
            if stems >= min_stems_per_ending:
                for typed in {skeleton(ending), skeleton(ending, chat=True)}:
                    self.ending_table[typed].append((ending, stems))

    def restore(self, typed: str) -> str | None:
        """The most plausible stem + ending for `typed`, or None. Kazakh letters the writer
        did type stay where they are."""
        word = typed.lower()
        if len(word) < MIN_WORD:
            return None
        fixed = [(i, ch) for i, ch in enumerate(word) if ch in KAZAKH_ONLY]
        best, best_score = None, -math.inf
        for cut in range(max(MIN_STEM, len(word) - MAX_ENDING), len(word)):
            head, tail = skeleton(word[:cut]), skeleton(word[cut:])
            endings = self.ending_table.get(tail)
            if not endings:
                continue
            for stem in self.stem_table.get(head, ()):
                for ending, stems in endings:
                    form = stem + ending
                    if not harmonious(stem, ending) or any(form[i] != ch for i, ch in fixed):
                        continue
                    score = (
                        math.log(self.stems[stem]) + math.log(stems) + self.stem_bonus * len(stem)
                    )
                    if score > best_score:
                        best, best_score = form, score
        return best if best and has_kazakh_letters(best) else None
