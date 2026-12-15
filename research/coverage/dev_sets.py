"""Development data for choosing how the program learns more words.

Two sets, neither is a test set:
- dev typos: data/processed/typos.csv;
- synthetic dev: reference sentences spoiled by rule. They are others than the 200 sentences of
  research/synthetic (the reported synthetic test), and both groups are left out of training.
"""

from __future__ import annotations

import csv
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from qazaq_nlp.data import TypoPair, load_slang, load_typos
from qazaq_nlp.evaluate import evaluate_autocorrect
from qazaq_nlp.synthetic import make_pairs, no_kazakh_letters, no_kazakh_letters_chat, random_typo
from qazaq_nlp.tokenize import words

sys.path.insert(0, str(Path(__file__).parents[1] / "synthetic"))
from eval_synthetic import split_reference

DEV_SEED = 99
DEV_SENTENCES = 300


def held_out_sentences(reference: list[str]) -> list[str]:
    """The sentences of both evaluations: research/synthetic first, then the development ones."""
    test, rest = split_reference(reference)
    long_enough = sorted({s for s in rest if len(words(s)) >= 4})
    return test + random.Random(DEV_SEED).sample(long_enough, DEV_SENTENCES)  # noqa: S311


@dataclass
class DevData:
    reference: list[str]  # training reference text: without both held-out groups
    chat: list[str]
    ru: dict[str, float]
    slang: dict
    typos: list[TypoPair]
    synthetic: dict[str, list[TypoPair]]

    @classmethod
    def load(cls, data: Path = Path("data"), train: str = "train_full.csv") -> DevData:
        processed = data / "processed"
        reference = (processed / "kk_reference.txt").read_text("utf-8").splitlines()
        held_out = held_out_sentences(reference)
        held = held_out[-DEV_SENTENCES:]
        excluded = set(held_out)
        with (data / "splits" / train).open(encoding="utf-8", newline="") as f:
            chat = [row["text"] for row in csv.DictReader(f)]
        rules = {
            "letters": no_kazakh_letters,
            "letters_chat": no_kazakh_letters_chat,
            "typo": random_typo(random.Random(DEV_SEED)),  # noqa: S311
        }
        return cls(
            reference=[s for s in reference if s not in excluded],
            chat=chat,
            ru=json.loads((data / "models" / "ru_freq.json").read_text("utf-8")),
            slang=load_slang(processed / "slang.csv"),
            typos=load_typos(processed / "typos.csv"),
            synthetic={name: make_pairs(held, rule) for name, rule in rules.items()},
        )

    def score(self, system) -> dict[str, float]:
        """The numbers that decide: real dev words first, then the synthetic ones."""
        dev = evaluate_autocorrect(system, self.typos).as_dict()
        out = {key: dev[key] for key in ("accuracy", "precision", "false_change", "top1", "top@3")}
        for name, pairs in self.synthetic.items():
            report = evaluate_autocorrect(system, pairs).as_dict()
            out[f"{name}:top1"] = report["top1"]
            out[f"{name}:broke"] = report["false_change"]
        return out
