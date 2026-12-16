"""Candidates for a word typed without Kazakh letters.

Two sources:
- word table: skeleton → correct forms seen in the lexicon (`калай → қалай`). Chat variant:
  і typed as ы (`бызге → бізге`).
- letter model: for words not in the table, each ambiguous letter is decided from the letters
  around it (up to 4 on each side, backing off to less context). Only used for suggestions
  unless enabled, because unseen chat words are often slang or typos.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict

from .alphabet import KAZAKH_ONLY, skeleton
from .lexicon import Lexicon

# Letters that may hide a Kazakh letter after stripping.
AMBIGUOUS = set("агкноухиы")
MAX_CONTEXT = 4


class Restorer:
    def __init__(self, lexicon: Lexicon, min_count: int = 3) -> None:
        self.lexicon = lexicon
        self.table: dict[str, Counter[str]] = defaultdict(Counter)
        self.letters: dict[tuple[str, str, str], Counter[str]] = defaultdict(Counter)
        for word, count in lexicon.kk.items():
            if count < min_count:
                continue
            plain = skeleton(word)
            chat = skeleton(word, chat=True)
            self.table[plain][word] += count
            if chat != plain:
                self.table[chat][word] += count
            weight = 1 + math.log(count)
            for skel in {plain, chat}:
                self._count_letters("^" + skel + "$", "^" + word + "$", weight)

    def _count_letters(self, skel: str, word: str, weight: float) -> None:
        if len(skel) != len(word):
            return
        for i in range(1, len(skel) - 1):
            if skel[i] not in AMBIGUOUS:
                continue
            for k in range(MAX_CONTEXT + 1):
                key = (skel[max(0, i - k) : i], skel[i + 1 : i + 1 + k], skel[i])
                self.letters[key][word[i]] += weight

    def candidates(self, typed: str) -> Counter[str]:
        """Correct forms whose skeleton matches the typed word, with counts."""
        return self.table.get(typed.lower(), Counter())

    def partial_candidates(self, typed: str) -> Counter[str]:
        """Forms for a word typed with some Kazakh letters but not all (`адемі → әдемі`).
        Every Kazakh letter the user did type must be in the same place in the candidate."""
        w = typed.lower()
        fixed = {i: ch for i, ch in enumerate(w) if ch in KAZAKH_ONLY}
        out: Counter[str] = Counter()
        for skel in {skeleton(w), skeleton(w, chat=True)}:
            for cand, count in self.table.get(skel, Counter()).items():
                if len(cand) == len(w) and all(cand[i] == ch for i, ch in fixed.items()):
                    out[cand] = count
        return out

    def by_letters(self, typed: str) -> str:
        s = "^" + typed.lower() + "$"
        out = []
        for i in range(1, len(s) - 1):
            ch = s[i]
            choice = ch
            if ch in AMBIGUOUS:
                for k in range(MAX_CONTEXT, -1, -1):
                    seen = self.letters.get((s[max(0, i - k) : i], s[i + 1 : i + 1 + k], ch))
                    if seen and sum(seen.values()) >= 3:
                        choice = seen.most_common(1)[0][0]
                        break
            out.append(choice)
        return "".join(out)
