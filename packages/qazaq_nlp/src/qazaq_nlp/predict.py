"""Next-word suggestions and completion of the word being typed.

Both rank words by the n-gram model. Completion also matches without Kazakh letters, so `кал`
finds `қалай`; a Kazakh letter the user did type has to match.
"""

from __future__ import annotations

import heapq
from bisect import bisect_left
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from functools import lru_cache

from .alphabet import has_kazakh_letters, is_cyrillic_word, match_case, skeleton
from .guard import is_sentence_start
from .lexicon import count_words
from .ngram import START, NGramModel
from .profanity import is_profane
from .tokenize import Kind, tokenize

# Interpolation weights for prediction. With little chat data most trigrams were never seen,
# so the unigram gets the largest share. Chosen on dev by perplexity (research/predict).
PREDICTION_WEIGHTS = (0.6, 0.3, 0.1)


def typed_frequencies(texts: Iterable[str], vocabulary: Mapping[str, float]) -> dict[str, float]:
    """Unigram table for prediction: how often people type each known word in chats.

    General word lists put book words first (`и`, `в`), which is not what a chat keyboard
    should offer. Words the chats never use keep a tiny share, in the general order.
    """
    counts = count_words(texts)
    total = sum(counts[w] for w in vocabulary) or 1
    return {
        w: counts[w] / total if counts[w] else general * 1e-3 for w, general in vocabulary.items()
    }


def names(texts: Iterable[str], share: float = 0.5) -> set[str]:
    """Words people write with a capital letter in the middle of a sentence at least `share`
    of the time: names of people and places. Chats are full of them, and a keyboard must not
    offer the names of the people in its training chats to someone else.
    """
    seen: Counter[str] = Counter()
    capital: Counter[str] = Counter()
    for text in texts:
        tokens = tokenize(text)
        for i, token in enumerate(tokens):
            word = token.text
            if token.kind is not Kind.WORD or not is_cyrillic_word(word):
                continue
            if is_sentence_start(tokens, i) or (word.isupper() and len(word) > 1):
                continue  # the capital says nothing here
            seen[word.lower()] += 1
            capital[word.lower()] += word[:1].isupper()
    return {w for w, n in seen.items() if capital[w] >= share * n}


class Predictor:
    def __init__(self, model: NGramModel, hidden: Iterable[str] = ()) -> None:
        """The known words are those of the model's unigram table, minus `hidden` ones
        (`names`) and swear words (`profanity`), which are never offered."""
        self.model = model
        hidden = set(hidden)
        self.words = {
            w: p for w, p in model.unigram.items() if w not in hidden and not is_profane(w)
        }
        # Sorted (spelling, word) pairs: all words with a prefix are one slice of the list.
        self.typed = sorted((w, w) for w in self.words)
        self.plain = sorted(
            {(s, w) for w in self.words for s in (skeleton(w), skeleton(w, chat=True))}
        )
        self._most_frequent = lru_cache(maxsize=4096)(self._most_frequent_uncached)
        self._followers = lru_cache(maxsize=4096)(self._followers_uncached)

    def next_words(self, left: Sequence[str], k: int = 3) -> list[str]:
        return self.complete(left, "", k)

    def complete(self, left: Sequence[str], prefix: str, k: int = 3) -> list[str]:
        lowered = prefix.lower()
        # Words that never followed this context differ only by frequency: k of them are enough.
        options = set(self._most_frequent(lowered, k))
        following = (w for w in self._followers(*self.model.context(left)) if _starts(w, lowered))
        options.update(word for word, _ in zip(following, range(k), strict=False))
        return [match_case(prefix, w) for w in self._best(options, left)[:k]]

    def _best(self, options: Iterable[str], left: Sequence[str]) -> list[str]:
        return sorted(options, key=lambda w: (self.model.prob(w, left), w), reverse=True)

    def _followers_uncached(self, a: str, b: str) -> list[str]:
        """Known words seen after this context, best first."""
        left = [w for w in (a, b) if w != START]
        return self._best((w for w in self.model.followers(left) if w in self.words), left)

    def _most_frequent_uncached(self, prefix: str, k: int) -> tuple[str, ...]:
        table = self.typed if has_kazakh_letters(prefix) else self.plain
        start = bisect_left(table, (prefix,))
        end = bisect_left(table, (prefix + "￿",))
        matches = {word for _, word in table[start:end]}
        return tuple(heapq.nlargest(k, matches, key=self.words.__getitem__))


def _starts(word: str, prefix: str) -> bool:
    if has_kazakh_letters(prefix):
        return word.startswith(prefix)
    return skeleton(word).startswith(prefix) or skeleton(word, chat=True).startswith(prefix)
