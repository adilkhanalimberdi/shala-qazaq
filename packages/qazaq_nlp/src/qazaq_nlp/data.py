"""Load the team's processed data and split it without leaks.

Files (data/processed/, never in git):
- corpus.csv: source, chat_id, message_id, user_id, date, text
- typos.csv:  typed, correct, is_slang, context
- slang.csv:  short, full, lang

The split is by whole group (a Telegram chat, a TikTok video, a Threads post), so the
same conversation never ends up in both train and test.
"""

from __future__ import annotations

import csv
import random
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

SPLITS = ("train", "dev", "test")
DEFAULT_FRACTIONS = {"train": 0.70, "dev": 0.15, "test": 0.15}
_TIE_ORDER = ("test", "dev", "train")


@dataclass(frozen=True, slots=True)
class Message:
    source: str
    chat_id: str
    message_id: int
    user_id: str
    date: str
    text: str

    @property
    def group(self) -> str:
        return f"{self.source}:{self.chat_id}"


@dataclass(frozen=True, slots=True)
class TypoPair:
    typed: str
    correct: str
    is_slang: bool
    context: str


@dataclass(frozen=True, slots=True)
class SlangEntry:
    short: str
    full: str
    lang: str

    @property
    def keep(self) -> bool:
        """No full form: the word is left as typed (ойбай, ой)."""
        return self.full == self.short


def _rows(path: Path, required: Sequence[str]) -> Iterable[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = set(required) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
        yield from reader


def load_corpus(path: Path) -> list[Message]:
    cols = ("source", "chat_id", "message_id", "user_id", "date", "text")
    return [
        Message(r["source"], r["chat_id"], int(r["message_id"]), r["user_id"], r["date"], r["text"])
        for r in _rows(path, cols)
    ]


def load_typos(path: Path) -> list[TypoPair]:
    cols = ("typed", "correct", "is_slang", "context")
    return [
        TypoPair(
            r["typed"], r["correct"], r["is_slang"].strip() in {"1", "true", "True"}, r["context"]
        )
        for r in _rows(path, cols)
    ]


def load_slang(path: Path) -> dict[str, SlangEntry]:
    entries = {}
    for r in _rows(path, ("short", "full", "lang")):
        e = SlangEntry(r["short"].strip().lower(), r["full"].strip().lower(), r["lang"].strip())
        entries[e.short] = e
    return entries


def assign_splits(
    sizes: dict[str, int],
    source_of: dict[str, str],
    fractions: dict[str, float] = DEFAULT_FRACTIONS,
    seed: int = 13,
) -> dict[str, str]:
    """Assign each group to train/dev/test, per source, close to the target fractions.

    Groups are placed largest first; each goes to the split that is furthest below its
    target. Ties are broken by a seeded shuffle, so the result is reproducible.
    """
    rng = random.Random(seed)  # noqa: S311 - reproducible split, not security
    by_source: dict[str, list[str]] = defaultdict(list)
    for group in sorted(sizes):
        by_source[source_of[group]].append(group)

    result: dict[str, str] = {}
    for source in sorted(by_source):
        groups = by_source[source]
        rng.shuffle(groups)
        groups.sort(key=lambda g: -sizes[g])  # stable: shuffle order breaks size ties
        total = sum(sizes[g] for g in groups)
        filled = dict.fromkeys(SPLITS, 0)
        for g in groups:
            # Deficit = how far the split is below its target. On a tie the bigger
            # evaluation set wins: test, then dev, then train.
            split = max(_TIE_ORDER, key=lambda s: fractions[s] * total - filled[s])
            result[g] = split
            filled[split] += sizes[g]
    return result


def split_messages(
    messages: Sequence[Message], seed: int = 13
) -> tuple[dict[str, list[Message]], dict[str, str]]:
    sizes = Counter(m.group for m in messages)
    source_of = {m.group: m.source for m in messages}
    assignment = assign_splits(dict(sizes), source_of, seed=seed)
    out: dict[str, list[Message]] = {s: [] for s in SPLITS}
    for m in messages:
        out[assignment[m.group]].append(m)
    return out, assignment


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def drop_test_contexts(messages: Sequence[Message], typos: Sequence[TypoPair]) -> list[Message]:
    """Remove messages that are used as context in typos.csv, so the test cannot leak into train."""
    held_out = {_norm(t.context) for t in typos if t.context.strip()}
    return [m for m in messages if _norm(m.text) not in held_out]
