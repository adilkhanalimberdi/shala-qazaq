"""Choose how to rank typo candidates, on the dev set only.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/autocorrect/tune_ranking.py

Tries every combination of shortlist size, language model and distance on the typo rows of
typos.csv and writes the best channel weight of each to research/autocorrect/ranking_grid.json
(counts only).
"""

from __future__ import annotations

import argparse
import json
from itertools import product
from pathlib import Path

from eval_autocorrect import load_texts

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import load_slang, load_typos
from qazaq_nlp.evaluate import category, left_context
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import NGramModel, rank
from qazaq_nlp.spell import SpellIndex, distance, levenshtein

SHORTLISTS = (40, 100, 200, 500)
CHANNEL_WEIGHTS = (1, 2, 3, 4, 6, 8, 12)
DISTANCES = {"weighted": distance, "plain": levenshtein}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train_full.csv"))
    ap.add_argument("--lexicon", type=Path, default=Path("data/models/lexicon.json"))
    ap.add_argument("--out", type=Path, default=Path("research/autocorrect/ranking_grid.json"))
    args = ap.parse_args()

    lex = Lexicon.load(args.lexicon)
    vocabulary = lex.vocabulary()
    restoring = Autocorrect(lex, load_slang(args.data / "slang.csv"), use_spell=False)
    typos = [p for p in load_typos(args.data / "typos.csv") if category(p) == "typo"]
    texts = load_texts(args.data, args.train)
    reference = (args.data / "kk_reference.txt").read_text(encoding="utf-8").splitlines()
    models = {
        "unigram": NGramModel(vocabulary),
        "n-gram, chat": NGramModel(vocabulary, texts[: -len(reference)]),
        "n-gram, chat + reference": NGramModel(vocabulary, texts),
    }

    rows = []
    for shortlist in SHORTLISTS:
        index = SpellIndex(vocabulary, shortlist)
        cases = []
        for pair in typos:
            typed, left = pair.typed.lower(), left_context(pair)
            restored = restoring.suggest(typed, left, k=3)
            found = [c for c, _ in index.candidates(typed)]
            cases.append((typed, pair.correct.lower(), left, restored, found))
        for (model_name, model), (distance_name, measure) in product(
            models.items(), DISTANCES.items()
        ):
            scores = []
            for weight in CHANNEL_WEIGHTS:
                top1 = top3 = 0
                for typed, correct, left, restored, found in cases:
                    ranked = rank(typed, found, left, model, weight, measure)
                    ranking = list(dict.fromkeys([*restored, *ranked]))[:3]
                    top1 += ranking[:1] == [correct]
                    top3 += correct in ranking
                scores.append((top1, top3, weight))
            top1, top3, weight = max(scores, key=lambda s: (s[0], s[1], -s[2]))
            rows.append(
                {
                    "shortlist": shortlist,
                    "model": model_name,
                    "distance": distance_name,
                    "channel_weight": weight,
                    "typos": len(typos),
                    "top1": top1,
                    "top3": top3,
                }
            )

    args.out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8", newline="\n")
    for row in rows:
        print(*row.values(), sep="\t")


if __name__ == "__main__":
    main()
