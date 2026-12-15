"""The labelled sheet -> data/processed/test_typos.csv, with checks.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/data/convert_labels.py
With a second labelled sheet, name both files:
    ... convert_labels.py "data/annotation/test_sheet - разметка.csv" <second labelled>.csv

Spaces around words and punctuation at their ends are removed. A row is dropped when `correct`
is empty, when its id is repeated or unknown, or when `typed` was edited. Rows with an unclear
slang mark are dropped too. Prints counts and row ids, never text. All files stay local.
"""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

from qazaq_nlp.tokenize import Kind, tokenize

COLUMNS = ("id", "typed", "correct", "is_slang", "context")
MIN_MISSPELLED = 200


def strip_punctuation(text: str) -> str:
    """`қалай?` -> `қалай`; punctuation inside is kept."""
    tokens = tokenize(text.strip())
    words = [i for i, t in enumerate(tokens) if t.kind is Kind.WORD]
    return "".join(t.text for t in tokens[words[0] : words[-1] + 1]) if words else text.strip()


def convert(
    rows: Sequence[Mapping[str, str]], original: Mapping[str, str]
) -> tuple[list[dict[str, str]], dict[str, list[str]]]:
    """(good rows, problem -> row ids). `original`: id -> typed in the unlabelled sheet."""
    repeated = {i for i, n in Counter(r["id"] for r in rows).items() if n > 1}
    good, problems = [], {}
    for row in rows:
        number, correct = row["id"].strip(), strip_punctuation(row["correct"])
        slang = row["is_slang"].strip()
        if number not in original:
            problem = "unknown id"
        elif number in repeated:
            problem = "repeated id"
        elif row["typed"].strip() != original[number].strip():
            problem = "typed was edited"
        elif not correct:
            problem = "correct is empty"
        elif slang not in ("", "0", "1"):
            problem = "is_slang is not 0, 1 or empty"
        else:
            typed = row["typed"].strip()
            is_slang = "1" if slang == "1" and typed.lower() != correct.lower() else "0"
            good.append(
                {
                    "id": number,
                    "typed": typed,
                    "correct": correct,
                    "is_slang": is_slang,
                    "context": row["context"],
                }
            )
            continue
        problems.setdefault(problem, []).append(number or "(no id)")
    return good, problems


def read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_originals(paths: Sequence[Path]) -> dict[str, str]:
    """id -> typed, from the unlabelled sheets that exist."""
    return {r["id"]: r["typed"] for path in paths if path.exists() for r in read(path)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("sheets", nargs="*", type=Path, help="labelled CSV files")
    ap.add_argument(
        "--original",
        nargs="+",
        type=Path,
        default=[Path(f"data/annotation/test_sheet{n}.csv") for n in ("", "_2")],
        help="the unlabelled sheets",
    )
    ap.add_argument("--out", type=Path, default=Path("data/processed/test_typos.csv"))
    args = ap.parse_args()

    sheets = args.sheets or [Path("data/annotation/test_sheet - разметка.csv")]
    original = read_originals(args.original)
    good, problems = convert([row for path in sheets for row in read(path)], original)
    for problem, ids in problems.items():
        print(f"dropped, {problem}: {len(ids)} rows, ids {', '.join(ids[:20])}")
    missed = len(original) - len({r["id"] for r in good})
    misspelled = sum(r["typed"].lower() != r["correct"].lower() for r in good)
    slang = sum(r["is_slang"] == "1" for r in good)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        writer.writerows(good)
    print(
        f"written {len(good)} rows ({missed} of the sheet not used): "
        f"{misspelled} misspelled, of them {slang} slang -> {args.out}"
    )
    if misspelled < MIN_MISSPELLED:
        print(f"the course asks for {MIN_MISSPELLED} misspelled words: label more rows")


if __name__ == "__main__":
    main()
