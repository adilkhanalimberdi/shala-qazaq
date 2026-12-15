"""Score next-word suggestions and completion on the dev split.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/predict/eval_predict.py

Trains on the chat train split (the reference text only in ablations), measures on
data/splits/dev.csv and writes aggregate numbers to research/predict/results.json (safe for git).
The `test` split is not read.

Two ways to count a hit: `exact`, the word as the person typed it, and `loose`, where Kazakh
letters are ignored (`қалай` counts for a typed `калай`).
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

from qazaq_nlp.alphabet import skeleton
from qazaq_nlp.evaluate import evaluate_ksr, evaluate_next_word, perplexity
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import WEIGHTS, NGramModel
from qazaq_nlp.predict import PREDICTION_WEIGHTS, Predictor, names, typed_frequencies
from qazaq_nlp.tokenize import words

UNKNOWN = "ѫ"  # stands for every word outside the perplexity vocabulary
SHARES = (0.25, 0.5, 1.0)  # parts of the chat train split, for the learning curve


def read_messages(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as f:
        return [row["text"] for row in csv.DictReader(f)]


def sentences(texts: list[str]) -> list[list[str]]:
    return [found for text in texts if (found := [w.lower() for w in words(text)])]


def loose(word: str) -> str:
    return skeleton(word.lower(), chat=True)


def score(predictor: Predictor, dev: list[list[str]]) -> dict[str, float]:
    out: dict[str, float] = {}
    for name, key in (("exact", str.lower), ("loose", loose)):
        next_word = evaluate_next_word(predictor.next_words, dev, key)
        out["positions"] = next_word["positions"]
        out[f"top1:{name}"] = next_word["top1"]
        out[f"top3:{name}"] = next_word["top3"]
        out[f"ksr:{name}"] = evaluate_ksr(predictor.complete, dev, key=key)["ksr"]
    return out


def dev_perplexity(
    texts: list[str], vocabulary: set[str], dev: list[list[str]], weights=WEIGHTS
) -> float:
    """Perplexity with one fixed vocabulary, so models with different data can be compared."""

    def known(sentence: list[str]) -> list[str]:
        return [w if w in vocabulary else UNKNOWN for w in sentence]

    mapped = [known(s) for s in sentences(texts)]
    counts = Counter(w for s in mapped for w in s)
    total = sum(counts.values()) + 0.1 * (len(vocabulary) + 1)
    unigram = {w: (counts[w] + 0.1) / total for w in [*vocabulary, UNKNOWN]}
    model = NGramModel(unigram, (" ".join(s) for s in mapped), weights)
    return round(perplexity(model.prob, [known(s) for s in dev]), 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--splits", type=Path, default=Path("data/splits"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train_kk_youtube.csv"))
    ap.add_argument("--ru-freq", type=Path, default=Path("data/models/ru_freq.json"))
    ap.add_argument("--out", type=Path, default=Path("research/predict/results.json"))
    args = ap.parse_args()

    reference = (args.data / "kk_reference.txt").read_text(encoding="utf-8").splitlines()
    chat = read_messages(args.train)
    dev = sentences(read_messages(args.splits / "dev.csv"))
    ru = json.loads(args.ru_freq.read_text(encoding="utf-8"))
    shuffled = random.Random(13).sample(chat, len(chat))  # noqa: S311 - reproducible, not security
    counts = Counter(w for s in sentences(reference + chat) for w in s)
    vocabulary = {w for w, c in counts.items() if c >= 2}

    def unigram(chat_texts: list[str]) -> dict[str, float]:
        return typed_frequencies(chat_texts, Lexicon.build(reference, chat_texts, ru).vocabulary())

    full = unigram(chat)
    general = Lexicon.build(reference, chat, ru).vocabulary()
    mixed = chat * 10 + reference
    # name: (unigram table, texts for bigrams and trigrams, interpolation weights)
    runs = {
        "baseline: frequent chat words": (full, chat, (1.0, 0.0, 0.0)),
        "n-gram, chat (default)": (full, chat, PREDICTION_WEIGHTS),
        "n-gram, chat, general word frequencies": (general, chat, PREDICTION_WEIGHTS),
        "n-gram, chat x10 + reference": (full, mixed, PREDICTION_WEIGHTS),
        "n-gram, reference only": (full, reference, PREDICTION_WEIGHTS),
        "n-gram, chat, weights 0.3/0.4/0.3": (full, chat, (0.3, 0.4, 0.3)),
        "n-gram, chat, lecture weights 0.1/0.3/0.6": (full, chat, WEIGHTS),
    }
    for share in SHARES[:-1]:
        part = shuffled[: int(len(chat) * share)]
        runs[f"n-gram, chat, {share:.0%} of train"] = (unigram(part), part, PREDICTION_WEIGHTS)

    hidden = names(chat)
    results = {}
    for name, (table, texts, weights) in runs.items():
        # With all the weight on the unigram the context changes nothing.
        model = NGramModel(table, texts if weights[0] < 1 else (), weights)
        results[name] = score(Predictor(model), dev)
        if name == "n-gram, chat (default)":
            # What the playground shows: the same model, names from the chats never offered.
            shown = "n-gram, chat, names hidden (playground)"
            results[shown] = {**score(Predictor(model, hidden), dev), "hidden_words": len(hidden)}
            print(shown, results[shown], flush=True)
        results[name]["perplexity"] = dev_perplexity(texts, vocabulary, dev, weights)
        results[name]["train_words"] = sum(len(s) for s in sentences(texts))
        print(name, results[name], flush=True)

    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
