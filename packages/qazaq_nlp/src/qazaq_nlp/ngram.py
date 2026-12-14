"""N-gram language model and candidate ranking with it.

Interpolation of unigram, bigram and trigram, as in the course (notebook 13):

    P(w | a b) = 0.1 * P(w) + 0.3 * P(w | b) + 0.6 * P(w | a b)

The unigram part comes from the lexicon word frequencies, so a word that never appeared in the
chat train split still has a probability. Bigrams and trigrams are counted over the given texts.

Ranking is a noisy channel: a candidate wins when it is both likely in this place and close to
what was typed.

    score = log P(candidate | left words) - CHANNEL_WEIGHT * edit distance
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence

from .spell import levenshtein
from .tokenize import words

START = "<s>"
WEIGHTS = (0.1, 0.3, 0.6)
FLOOR = 1e-12
# How much one edit costs against the word probability. Chosen on dev (research/autocorrect).
CHANNEL_WEIGHT = 3.0


class NGramModel:
    def __init__(
        self,
        unigram: Mapping[str, float],
        texts: Iterable[str] = (),
        weights: tuple[float, float, float] = WEIGHTS,
    ) -> None:
        """`unigram`: word -> relative frequency. `texts`: one message per item."""
        self.unigram = unigram
        self.weights = weights
        self.bigrams: Counter[tuple[str, str]] = Counter()
        self.trigrams: Counter[tuple[str, str, str]] = Counter()
        self.bigram_contexts: Counter[str] = Counter()
        self.trigram_contexts: Counter[tuple[str, str]] = Counter()
        for text in texts:
            self._count([w.lower() for w in words(text)])

    def _count(self, sentence: list[str]) -> None:
        padded = [START, START, *sentence]
        for a, b, word in zip(padded, padded[1:], padded[2:], strict=False):
            self.bigrams[b, word] += 1
            self.bigram_contexts[b] += 1
            self.trigrams[a, b, word] += 1
            self.trigram_contexts[a, b] += 1

    def prob(self, word: str, left: Sequence[str] = ()) -> float:
        """Probability of `word` after the words in `left` (the message typed so far)."""
        word = word.lower()
        a, b = [START, START, *(w.lower() for w in words(" ".join(left)))][-2:]
        unigram_weight, bigram_weight, trigram_weight = self.weights
        p = unigram_weight * self.unigram.get(word, 0.0)
        if seen := self.bigram_contexts[b]:
            p += bigram_weight * self.bigrams[b, word] / seen
        if seen := self.trigram_contexts[a, b]:
            p += trigram_weight * self.trigrams[a, b, word] / seen
        return max(p, FLOOR)


def rank(
    typed: str,
    candidates: Iterable[str],
    left: Sequence[str],
    model: NGramModel,
    channel_weight: float = CHANNEL_WEIGHT,
    measure: Callable[[str, str], float] = levenshtein,
) -> list[str]:
    """Candidates for `typed`, best first."""

    def score(candidate: str) -> float:
        return math.log(model.prob(candidate, left)) - channel_weight * measure(typed, candidate)

    return sorted(candidates, key=score, reverse=True)
