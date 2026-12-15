"""The final test: run once on the labelled test set (data/processed/test_typos.csv).

Usage (from the repo root), only after both labelled sheets are converted
(research/data/convert_labels.py):
    uv run --project packages/qazaq_nlp python research/final/final_test.py

The test set is put aside: nothing was tuned on it. The script refuses to run when the result
file already exists (the test is used once) and when the set has fewer than 200 misspelled
words (the course minimum). `--allow-small` and another `--test`/`--out` are for a dry run on
the development set only. `--all-labelled` runs the real test below the minimum once every
labelled row is in: the course takes real or rule-generated misspelled words, and the
rule-generated set (research/synthetic) has more than 200; the result file says so.

Writes aggregate numbers to research/final/results.json (safe for git) and the mistakes to
data/reports/final_errors.csv (local only: it has corpus words).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import TypoPair, load_slang, load_typos
from qazaq_nlp.evaluate import Identity, NearestWord, evaluate_autocorrect
from qazaq_nlp.keyboard import (
    TYPO_FIX_EDITS,
    build_autocorrect,
    read_messages,
    read_public_counts,
)

MIN_MISSPELLED = 200


def count_misspelled(pairs: list[TypoPair]) -> int:
    return sum(p.typed.lower() != p.correct.lower() for p in pairs)


def check_ready(misspelled: int, out: Path, allow_small: bool) -> str | None:
    """Why the test must not run now, or None."""
    if out.exists():
        return f"{out} exists: the test set is used once. Nothing was run."
    if misspelled < MIN_MISSPELLED and not allow_small:
        return f"only {misspelled} misspelled words, the course asks for {MIN_MISSPELLED}."
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--test", type=Path, default=Path("data/processed/test_typos.csv"))
    ap.add_argument("--out", type=Path, default=Path("research/final/results.json"))
    ap.add_argument("--errors", type=Path, default=Path("data/reports/final_errors.csv"))
    ap.add_argument("--allow-small", action="store_true", help="dry run only")
    ap.add_argument("--all-labelled", action="store_true", help="real test below the minimum")
    args = ap.parse_args()

    pairs = load_typos(args.test)
    small_ok = args.allow_small or args.all_labelled
    problem = check_ready(count_misspelled(pairs), args.out, small_ok)
    if problem:
        sys.exit(problem)

    processed = args.data / "processed"
    slang = load_slang(processed / "slang.csv")
    keyboard = build_autocorrect(
        (processed / "kk_reference.txt").read_text("utf-8").splitlines(),
        read_messages(args.data / "splits" / "train_full.csv"),
        json.loads((args.data / "models" / "ru_freq.json").read_text("utf-8")),
        slang,
        read_public_counts(args.data),
        fix_edits=TYPO_FIX_EDITS,  # v5, the system this test was run for
    )
    # Every version on the same words, built from the parts of the final one (as on dev).
    lexicon, model = keyboard.lexicon, keyboard.language_model
    versions = {
        "v1 restore": Autocorrect(lexicon, slang, use_partial=False, use_spell=False),
        "v2 strict": Autocorrect(lexicon, slang, suggest_shortlist=40),
        "v3 lm ranking": Autocorrect(lexicon, slang, language_model=model),
        "v4 back-off": Autocorrect(lexicon, slang, language_model=model, backoff=keyboard.backoff),
    }
    systems = {
        "M0 identity": Identity(),
        "B1 nearest word": NearestWord(keyboard.lexicon.vocabulary()),
        **versions,
        "v5 one-edit fix (default)": keyboard,
    }
    results = {}
    for name, system in systems.items():
        report = evaluate_autocorrect(system, pairs)
        results[name] = report.as_dict()
        if system is keyboard:
            args.errors.parent.mkdir(parents=True, exist_ok=True)
            with args.errors.open("w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["typed", "correct", "got"])
                writer.writerows(report.errors)
        print(name, {k: results[name][k] for k in ("accuracy", "precision", "top1", "top@3")})
    misspelled = count_misspelled(pairs)
    results["test_set"] = {"words": len(pairs), "misspelled": misspelled}
    if misspelled < MIN_MISSPELLED:
        results["test_set"]["note"] = (
            f"below the course minimum of {MIN_MISSPELLED}: every labelled row is in; the "
            "rule-generated set in research/synthetic has more than 200 misspelled words"
        )
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    main()
