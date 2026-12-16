"""Autocorrect on text spoiled by rule, from reference sentences the models never saw.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/synthetic/eval_synthetic.py

200 sentences of the Kazakh reference text are held out. The word list and the language model
are rebuilt without them, so nothing is tested on text it learned from. No setting is chosen
here. Writes aggregate numbers to research/synthetic/results.json (safe for git).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from functools import lru_cache
from pathlib import Path

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import load_slang
from qazaq_nlp.evaluate import Identity, NearestWord, evaluate_autocorrect
from qazaq_nlp.keyboard import TYPO_FIX_EDITS, build_backoff
from qazaq_nlp.lexicon import AUTOCORRECT_CHAT_MIN_COUNT, Lexicon
from qazaq_nlp.ngram import NGramModel
from qazaq_nlp.synthetic import (
    make_pairs,
    no_kazakh_letters,
    no_kazakh_letters_chat,
    random_typo,
)
from qazaq_nlp.tokenize import words

SEED = 13
HELD_OUT = 200


class CachedNearestWord(NearestWord):
    """The baseline searches the whole word list, and text repeats words."""

    def __init__(self, vocabulary: dict[str, float]) -> None:
        super().__init__(vocabulary)
        self._search = lru_cache(maxsize=None)(super().suggest)

    def suggest(self, word: str, left, k: int = 3) -> list[str]:
        return self._search(word, (), k)


def split_reference(sentences: list[str]) -> tuple[list[str], list[str]]:
    """(held out, the rest). Copies of a held-out sentence are dropped from the rest too."""
    long_enough = sorted({s for s in sentences if len(words(s)) >= 4})
    held = random.Random(SEED).sample(long_enough, HELD_OUT)  # noqa: S311 - reproducible
    excluded = set(held)
    return held, [s for s in sentences if s not in excluded]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train_full.csv"))
    ap.add_argument("--public", type=Path, default=Path("data/external/kk_words_eval.json"))
    ap.add_argument("--ru-freq", type=Path, default=Path("data/models/ru_freq.json"))
    ap.add_argument("--out", type=Path, default=Path("research/synthetic/results.json"))
    args = ap.parse_args()

    reference = (args.data / "kk_reference.txt").read_text(encoding="utf-8").splitlines()
    held, rest = split_reference(reference)
    with args.train.open(encoding="utf-8", newline="") as f:
        chat = [row["text"] for row in csv.DictReader(f)]
    ru = json.loads(args.ru_freq.read_text(encoding="utf-8"))
    lex = Lexicon.build(
        rest,
        chat,
        ru,
        chat_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
        chat_vocab_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
    )
    slang = load_slang(args.data / "slang.csv")
    model = NGramModel(lex.vocabulary(), chat + rest)
    backoff = build_backoff(lex, json.loads(args.public.read_text("utf-8")))
    systems = {
        "M0 identity": Identity(),
        "B1 nearest word": CachedNearestWord(lex.vocabulary()),
        "v1 restore": Autocorrect(lex, slang, use_spell=False),
        "v2 strict": Autocorrect(lex, slang, suggest_shortlist=40),
        "v3 lm ranking": Autocorrect(lex, slang, language_model=model),
        "v4 back-off": Autocorrect(lex, slang, language_model=model, backoff=backoff),
        "v5 one-edit fix (default)": Autocorrect(
            lex, slang, language_model=model, backoff=backoff, fix_edits=TYPO_FIX_EDITS
        ),
    }
    rules = {
        "no_kazakh_letters": no_kazakh_letters,
        "no_kazakh_letters_chat": no_kazakh_letters_chat,
        "random_typo": random_typo(random.Random(SEED)),  # noqa: S311 - reproducible
    }

    results = {}
    for rule, corrupt in rules.items():
        pairs = make_pairs(held, corrupt)
        results[rule] = {}
        for name, system in systems.items():
            results[rule][name] = evaluate_autocorrect(system, pairs).as_dict()
            r = results[rule][name]
            print(rule, name, {key: r[key] for key in SHOWN}, flush=True)

    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")


SHOWN = ("pairs", "misspelled", "accuracy", "precision", "false_change", "top1", "top@3")

if __name__ == "__main__":
    main()
