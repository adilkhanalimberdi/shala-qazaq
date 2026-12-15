"""The keyboard with the settings chosen on the development data, built from the local data.

One place, so the playground, the evaluations and the defense notebook use the same system.
"""

from __future__ import annotations

import csv
import gzip
import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from .autocorrect import Autocorrect
from .backoff import Backoff
from .data import SlangEntry, load_slang
from .lexicon import AUTOCORRECT_CHAT_MIN_COUNT, Lexicon
from .morphology import SuffixRestorer
from .ngram import NGramModel

# Chosen on dev (research/coverage): words the public corpora have 5 times or more, and endings
# that at least 100 stems take.
BACKOFF_MIN_COUNT = 5
ENDING_MIN_STEMS = 100
# The v5 rule: an unknown word is replaced by its best suggestion when that is one edit away.
# Chosen on dev, but on the real test it broke 6.9% of correct words against 2.0% without it
# (research/final), so the keyboard leaves it off unless asked (`fix_edits`).
TYPO_FIX_EDITS = 1


def build_backoff(lexicon: Lexicon, public_counts: Mapping[str, int]) -> Backoff:
    """`public_counts`: word -> count in the public corpora. Empty: only our own endings."""
    big = {w: n for w, n in public_counts.items() if n >= BACKOFF_MIN_COUNT}
    stems = Counter(lexicon.kk)
    stems.update(big)
    return Backoff(big, SuffixRestorer(stems, min_stems_per_ending=ENDING_MIN_STEMS))


def build_autocorrect(
    reference: Sequence[str],
    chat: Sequence[str],
    ru_freq: Mapping[str, float],
    slang: Mapping[str, SlangEntry],
    public_counts: Mapping[str, int],
    fix_edits: int = 0,
) -> Autocorrect:
    """`reference`: Kazakh sentences. `chat`: train messages. `fix_edits`: `TYPO_FIX_EDITS` for
    v5, 0 (the default) for v4."""
    lexicon = Lexicon.build(
        reference,
        chat,
        ru_freq,
        chat_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
        chat_vocab_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
    )
    return Autocorrect(
        lexicon,
        slang,
        language_model=NGramModel(lexicon.vocabulary(), [*chat, *reference]),
        backoff=build_backoff(lexicon, public_counts),
        fix_edits=fix_edits,
    )


def read_messages(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as f:
        return [row["text"] for row in csv.DictReader(f)]


def read_reference(processed: Path) -> list[str]:
    """The Kazakh reference sentences, plain or gzipped (the public bundle ships it gzipped)."""
    plain = processed / "kk_reference.txt"
    if plain.exists():
        return plain.read_text("utf-8").splitlines()
    with gzip.open(processed / "kk_reference.txt.gz", "rt", encoding="utf-8") as f:
        return f.read().splitlines()


def read_public_counts(data: Path) -> dict[str, int]:
    """data/external/kk_words.json (research/corpus), or nothing when it was not made."""
    path = data / "external" / "kk_words.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def load_autocorrect(data: Path, public_only: bool = False) -> Autocorrect:
    """The keyboard from the local `data/` folder (never in git).

    `public_only` leaves the chats out: the result needs only public text and can be shown.
    """
    processed = data / "processed"
    chat = [] if public_only else read_messages(data / "splits" / "train_full.csv")
    return build_autocorrect(
        read_reference(processed),
        chat,
        json.loads((data / "models" / "ru_freq.json").read_text("utf-8")),
        load_slang(processed / "slang.csv"),
        read_public_counts(data),
    )
