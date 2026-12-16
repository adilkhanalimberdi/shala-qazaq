"""Spelling candidates for typos: char n-gram TF-IDF retrieval + weighted edit distance.

1. Retrieval: every known word is indexed by its character 2- and 3-grams (with `^` and `$`
   at the edges), weighted by TF-IDF. The typed word's n-grams pull the closest words fast.
2. Ranking: the shortlist is ranked by a weighted Damerau-Levenshtein distance, where common
   chat slips are cheap (neighbouring keys, a dropped vowel, swapped letters, к for қ),
   plus a small bonus for frequent words.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Mapping

from .alphabet import STRIP

VOWELS = set("аәеёиіоөуұүыэюя")
_ROWS = ["йцукенгшщзхъ", "фывапролджэ", "ячсмитьбю"]
NEIGHBOURS: dict[str, set[str]] = defaultdict(set)
for r, row in enumerate(_ROWS):
    for c, ch in enumerate(row):
        for dr, dc in ((0, -1), (0, 1), (-1, 0), (-1, 1), (1, 0), (1, -1)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < len(_ROWS) and 0 <= cc < len(_ROWS[rr]):
                NEIGHBOURS[ch].add(_ROWS[rr][cc])
_PLAIN = {chr(k): v for k, v in STRIP.items()}  # қ -> к ...


def sub_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    if _PLAIN.get(a) == b or _PLAIN.get(b) == a or {a, b} == {"і", "ы"}:
        return 0.2  # Kazakh letter vs. its Russian-keyboard stand-in
    if b in NEIGHBOURS.get(a, ()):
        return 0.6
    return 1.0


def indel_cost(ch: str) -> float:
    return 0.6 if ch in VOWELS else 1.0


def distance(typed: str, word: str) -> float:
    """Weighted Damerau-Levenshtein (optimal string alignment)."""
    n, m = len(typed), len(word)
    d = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = d[i - 1][0] + indel_cost(typed[i - 1])
    for j in range(1, m + 1):
        d[0][j] = d[0][j - 1] + indel_cost(word[j - 1])
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(
                d[i - 1][j] + indel_cost(typed[i - 1]),  # extra letter typed
                d[i][j - 1] + indel_cost(word[j - 1]),  # letter missed
                d[i - 1][j - 1] + sub_cost(typed[i - 1], word[j - 1]),
            )
            if (
                i > 1
                and j > 1
                and typed[i - 1] == word[j - 2]
                and typed[i - 2] == word[j - 1]
                and typed[i - 1] != typed[i - 2]
            ):
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 0.5)
    return d[n][m]


def levenshtein(a: str, b: str, limit: float = math.inf) -> int:
    """Plain edit distance. Stops early with a value above `limit` once it cannot be met."""
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b))
            )
        previous = current
        if min(previous) > limit:
            break
    return previous[-1]


def ngrams(word: str) -> Counter[str]:
    w = f"^{word}$"
    grams: Counter[str] = Counter()
    for n in (2, 3):
        grams.update(w[i : i + n] for i in range(len(w) - n + 1))
    return grams


class SpellIndex:
    def __init__(self, vocab: Mapping[str, float], shortlist: int = 40) -> None:
        """`vocab`: known word -> relative frequency."""
        self.words = list(vocab)
        self.freq = dict(vocab)
        self.shortlist = shortlist
        df: Counter[str] = Counter()
        grams_of = [ngrams(w) for w in self.words]
        for grams in grams_of:
            df.update(grams.keys())
        total = len(self.words)
        self.idf = {g: math.log(total / c) for g, c in df.items()}
        self.postings: dict[str, list[tuple[int, float]]] = defaultdict(list)
        self.norms: list[float] = []
        for i, grams in enumerate(grams_of):
            weights = {g: tf * self.idf[g] for g, tf in grams.items()}
            norm = math.sqrt(sum(v * v for v in weights.values())) or 1.0
            self.norms.append(norm)
            for g, v in weights.items():
                self.postings[g].append((i, v))

    def retrieve(self, typed: str, shortlist: int | None = None) -> list[str]:
        q = {g: tf * self.idf.get(g, 0.0) for g, tf in ngrams(typed).items()}
        q_norm = math.sqrt(sum(v * v for v in q.values())) or 1.0
        scores: dict[int, float] = defaultdict(float)
        for g, qv in q.items():
            if qv:
                for i, v in self.postings.get(g, ()):
                    scores[i] += qv * v
        best = sorted(scores, key=lambda i: -scores[i] / (self.norms[i] * q_norm))
        return [self.words[i] for i in best[: shortlist or self.shortlist]]

    def candidates(
        self, typed: str, max_distance: float = 2.0, shortlist: int | None = None
    ) -> list[tuple[str, float]]:
        """(word, distance), ordered by distance minus a small frequency bonus.

        The bonus only orders the list; the returned number is the plain distance, which is
        what the autocorrect thresholds compare against.
        """
        t = typed.lower()
        out = []
        for w in self.retrieve(t, shortlist):
            if w == t:
                continue
            dist = distance(t, w)
            if dist <= max_distance:
                bonus = 0.05 * math.log10(self.freq[w] * 1e9 + 1)
                out.append((w, dist - bonus, dist))
        out.sort(key=lambda x: x[1])
        return [(w, dist) for w, _, dist in out]
