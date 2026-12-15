"""Make the sheet for labelling the new test set (track D).

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/data/make_annotation_sheet.py

Takes words from the test split only, skips messages already used in typos.csv (our dev set),
and mixes likely errors (unknown words, Kazakh words typed without Kazakh letters) with ordinary
words, so the test also measures how often correct words get broken. No model suggestions are
shown: the person labelling writes the correct form themselves, in the writer's own style.

A second sheet, when the first one has too few misspelled words:
    ... make_annotation_sheet.py --exclude data/annotation/test_sheet.csv \
        --out data/annotation/test_sheet_2.csv --suspects 900 --ordinary 0 --seed 8

Output (local only): data/annotation/test_sheet.csv with columns
id, typed, correct, is_slang, context. `correct` and `is_slang` are left empty.
"""

from __future__ import annotations

import argparse
import csv
import random
from pathlib import Path

from qazaq_nlp.alphabet import has_kazakh_letters, is_cyrillic_word
from qazaq_nlp.data import load_corpus, load_typos
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.restore import Restorer
from qazaq_nlp.tokenize import Kind, tokenize


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", type=Path, default=Path("data/splits/test.csv"))
    ap.add_argument("--dev", type=Path, default=Path("data/processed/typos.csv"))
    ap.add_argument("--lexicon", type=Path, default=Path("data/models/lexicon.json"))
    ap.add_argument("--out", type=Path, default=Path("data/annotation/test_sheet.csv"))
    ap.add_argument("--suspects", type=int, default=400)
    ap.add_argument("--ordinary", type=int, default=150)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument(
        "--exclude", type=Path, help="an earlier sheet: skip its words and continue its ids"
    )
    args = ap.parse_args()
    done: set[tuple[str, str]] = set()
    first_id = 1
    if args.exclude:
        with args.exclude.open(encoding="utf-8-sig", newline="") as f:
            earlier = list(csv.DictReader(f))
        done = {(row["typed"].lower(), row["context"]) for row in earlier}
        first_id = max(int(row["id"]) for row in earlier) + 1

    messages = load_corpus(args.test)
    dev_contexts = {" ".join(t.context.lower().split()) for t in load_typos(args.dev)}
    lex = Lexicon.load(args.lexicon)
    restorer = Restorer(lex)

    suspects, ordinary = [], []
    for m in messages:
        if " ".join(m.text.lower().split()) in dev_contexts:
            continue
        seen_here = set()
        for tok in tokenize(m.text):
            w = tok.text.lower()
            if tok.kind is not Kind.WORD or len(w) < 2 or not is_cyrillic_word(w) or w in seen_here:
                continue
            seen_here.add(w)
            if (w, m.text) in done:
                continue
            known = lex.p_kk(w) or lex.p_ru(w)
            stripped_kazakh = not has_kazakh_letters(w) and bool(restorer.candidates(w))
            (suspects if (not known or stripped_kazakh) else ordinary).append((tok.text, m.text))

    rng = random.Random(args.seed)  # noqa: S311 - reproducible sample
    picked = rng.sample(suspects, min(args.suspects, len(suspects)))
    picked += rng.sample(ordinary, min(args.ordinary, len(ordinary)))
    rng.shuffle(picked)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "typed", "correct", "is_slang", "context"])
        for i, (typed, context) in enumerate(picked, first_id):
            w.writerow([i, typed, "", "", context])
    print(
        f"test messages {len(messages)}; candidates: {len(suspects)} likely errors, "
        f"{len(ordinary)} ordinary; sheet rows {len(picked)} -> {args.out}"
    )


if __name__ == "__main__":
    main()
