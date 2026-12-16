"""Save the keyboard's counts to one file and load them back, without any message text.

A server that loads this file needs no chat: it gets word counts, word pair and triple counts
and their context totals. Together with `share` this is what may leave the team's computers.

The file is gzipped JSON. Word sequences are written as one string with words joined by a space
(no word has a space in it).
"""

from __future__ import annotations

import gzip
import json
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

from .autocorrect import Autocorrect
from .data import SlangEntry
from .keyboard import build_backoff
from .lexicon import Lexicon
from .ngram import NGramModel
from .predict import Predictor

FORMAT = 1


def _sequences(counts: Mapping[tuple[str, ...], int]) -> dict[str, int]:
    return {" ".join(gram): count for gram, count in counts.items()}


def _tuples(counts: Mapping[str, int]) -> Counter[tuple[str, ...]]:
    # One copy of each word for all the sequences it is in: the counts take a third of the memory.
    return Counter(
        {tuple(sys.intern(w) for w in gram.split(" ")): count for gram, count in counts.items()}
    )


def _model_counts(model: NGramModel) -> dict:
    return {
        "weights": list(model.weights),
        "bigrams": _sequences(model.bigrams),
        "trigrams": _sequences(model.trigrams),
        "bigram_contexts": dict(model.bigram_contexts),
        "trigram_contexts": _sequences(model.trigram_contexts),
    }


def _model(unigram: Mapping[str, float], data: Mapping, followers: bool = True) -> NGramModel:
    """`followers`: also index which words follow which (only next-word suggestions need it)."""
    model = NGramModel(unigram, (), tuple(data["weights"]))
    model.bigrams = _tuples(data["bigrams"])
    model.trigrams = _tuples(data["trigrams"])
    model.bigram_contexts = Counter(data["bigram_contexts"])
    model.trigram_contexts = _tuples(data["trigram_contexts"])
    if not followers:
        return model
    for b, word in model.bigrams:
        model.after_one[b].add(word)
    for a, b, word in model.trigrams:
        model.after_two[a, b].add(word)
    return model


def save_keyboard(path: Path, autocorrect: Autocorrect, predictor: Predictor) -> None:
    """`autocorrect` needs a language model. Russian frequencies and the slang list are public
    and travel as their own files."""
    if autocorrect.language_model is None:
        raise ValueError("autocorrect has no language model")
    lexicon = autocorrect.lexicon
    data = {
        "format": FORMAT,
        "lexicon": {"kk": dict(lexicon.kk), "chat": dict(lexicon.chat)},
        "autocorrect": _model_counts(autocorrect.language_model),
        "prediction": {
            "unigram": dict(predictor.words),
            **_model_counts(predictor.model),
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def load_keyboard(
    path: Path,
    ru_freq: Mapping[str, float],
    slang: Mapping[str, SlangEntry],
    public_counts: Mapping[str, int],
) -> tuple[Autocorrect, Predictor]:
    """The keyboard saved by `save_keyboard`, v4 (`keyboard.build_autocorrect` defaults)."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    if data.get("format") != FORMAT:
        raise ValueError(f"{path}: unknown format {data.get('format')!r}")
    lexicon = Lexicon(
        kk=Counter(data["lexicon"]["kk"]), ru=dict(ru_freq), chat=Counter(data["lexicon"]["chat"])
    )
    autocorrect = Autocorrect(
        lexicon,
        slang,
        language_model=_model(lexicon.vocabulary(), data["autocorrect"], followers=False),
        backoff=build_backoff(lexicon, public_counts),
    )
    prediction = data["prediction"]
    predictor = Predictor(_model(prediction["unigram"], prediction))
    return autocorrect, predictor
