"""Chat text that a shared model may learn from: common language only.

A model learns what it counts. Counts from private chats can give away a rare word or a whole
phrase from them to anyone who types its first words. A shared model therefore learns only
words and word sequences (two or three words) that many messages from more than one chat use,
and never a name. Everything else is cut out of the messages before counting, so no word pair
ever spans a removed word.

    keep(x) = messages with x >= min_messages  and  (x is in two chats or more, if asked)
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from .ngram import START
from .tokenize import words


@dataclass(frozen=True)
class Message:
    chat: str
    text: str


@dataclass(frozen=True)
class Thresholds:
    min_messages: int = 5
    several_chats: bool = True


def _common(found: Iterable[tuple[str, Iterable[str]]], thresholds: Thresholds) -> set[str]:
    """Keys seen in enough messages and chats. `found`: (chat, keys of one message)."""
    messages: Counter[str] = Counter()
    first_chat: dict[str, str] = {}
    several_chats: set[str] = set()
    for chat, keys in found:
        for key in set(keys):
            messages[key] += 1
            if first_chat.setdefault(key, chat) != chat:
                several_chats.add(key)
    return {
        key
        for key, count in messages.items()
        if count >= thresholds.min_messages
        and (not thresholds.several_chats or key in several_chats)
    }


def _grams(tokens: Sequence[str], n: int) -> list[str]:
    return [" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]


@dataclass
class CommonLanguage:
    """The words, word pairs and word triples a shared model may learn."""

    words: set[str]
    pairs: set[str]
    triples: set[str]

    @classmethod
    def find(
        cls,
        messages: Sequence[Message],
        hidden: Iterable[str] = (),
        thresholds: Thresholds = Thresholds(),
    ) -> CommonLanguage:
        """`hidden`: words never kept, however common (names)."""
        lowered = [(m.chat, [w.lower() for w in words(m.text)]) for m in messages]
        common_words = _common(lowered, thresholds) - set(hidden)
        # A pair can only be common when both its words are (and a triple when its pairs are),
        # so the rarer sequences are never counted at all.
        runs = [(chat, run) for chat, tokens in lowered for run in _runs(tokens, common_words)]
        pairs = _common(((chat, _grams(run, 2)) for chat, run in runs), thresholds)
        triples = _common(
            (
                (chat, [t for t in _grams(run, 3) if t.rsplit(" ", 1)[0] in pairs])
                for chat, run in runs
            ),
            thresholds,
        )
        return cls(common_words, pairs, {t for t in triples if t.split(" ", 1)[1] in pairs})

    def segments(self, texts: Iterable[str]) -> list[str]:
        """Each text cut into runs of common words; a removed word ends a run."""
        return [
            " ".join(run)
            for text in texts
            for run in _runs([w.lower() for w in words(text)], self.words)
        ]

    def keeps(self, gram: Sequence[str]) -> bool:
        """Whether a counted word sequence may stay in the model. `<s>` (a message start)
        says nothing about the writer and is left out of the check."""
        found = [w for w in gram if w != START]
        known = {1: self.words, 2: self.pairs, 3: self.triples}.get(len(found), set())
        return not found or " ".join(found) in known


def _runs(tokens: Sequence[str], allowed: set[str]) -> list[list[str]]:
    runs: list[list[str]] = [[]]
    for token in tokens:
        if token in allowed:
            runs[-1].append(token)
        elif runs[-1]:
            runs.append([])
    return [run for run in runs if run]
