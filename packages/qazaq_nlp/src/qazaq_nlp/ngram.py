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
from collections import Counter, defaultdict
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
        self.after_one: dict[str, set[str]] = defaultdict(set)
        self.after_two: dict[tuple[str, str], set[str]] = defaultdict(set)
        for text in texts:
            self._count([w.lower() for w in words(text)])

    def prune(self, keep: Callable[[tuple[str, ...]], bool]) -> None:
        """Forget the word sequences `keep` rejects, also as contexts. A kept context keeps its
        total, so the kept sequences keep their probabilities and the forgotten ones fall back
        to the shorter context."""
        self.bigrams = Counter({g: c for g, c in self.bigrams.items() if keep(g)})
        self.trigrams = Counter({g: c for g, c in self.trigrams.items() if keep(g)})
        self.bigram_contexts = Counter(
            {b: c for b, c in self.bigram_contexts.items() if keep((b,))}
        )
        self.trigram_contexts = Counter(
            {ab: c for ab, c in self.trigram_contexts.items() if keep(ab)}
        )
        self.after_one, self.after_two = defaultdict(set), defaultdict(set)
        for b, word in self.bigrams:
            self.after_one[b].add(word)
        for a, b, word in self.trigrams:
            self.after_two[a, b].add(word)

    def _count(self, sentence: list[str]) -> None:
        padded = [START, START, *sentence]
        for a, b, word in zip(padded, padded[1:], padded[2:], strict=False):
            self.bigrams[b, word] += 1
            self.bigram_contexts[b] += 1
            self.trigrams[a, b, word] += 1
            self.trigram_contexts[a, b] += 1
            self.after_one[b].add(word)
            self.after_two[a, b].add(word)

    def context(self, left: Sequence[str]) -> tuple[str, str]:
        """The two words before the cursor, `<s>` where the message is shorter."""
        a, b = [START, START, *(w.lower() for w in words(" ".join(left)))][-2:]
        return a, b

    def followers(self, left: Sequence[str]) -> set[str]:
        """Words seen after the last one or two words of `left`."""
        a, b = self.context(left)
        return self.after_one.get(b, set()) | self.after_two.get((a, b), set())

    def prob(self, word: str, left: Sequence[str] = ()) -> float:
        """Probability of `word` after the words in `left` (the message typed so far)."""
        word = word.lower()
        a, b = self.context(left)
        unigram_weight, bigram_weight, trigram_weight = self.weights
        p = unigram_weight * self.unigram.get(word, 0.0)
        used = unigram_weight
        if seen := self.bigram_contexts[b]:
            p += bigram_weight * self.bigrams[b, word] / seen
            used += bigram_weight
        if seen := self.trigram_contexts[a, b]:
            p += trigram_weight * self.trigrams[a, b, word] / seen
            used += trigram_weight
        # An unseen context gives its weight to the others, so probabilities still sum to 1.
        return max(p / used, FLOOR)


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
