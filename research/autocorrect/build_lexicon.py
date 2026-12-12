"""Build the word lexicon for autocorrect from local data.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp --group research \
        python research/autocorrect/build_lexicon.py

Inputs (local only): data/processed/kk_reference.txt, data/splits/train.csv.
Output (local only): data/models/lexicon.json. Prints sizes, never text.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from wordfreq import top_n_list, word_frequency

from qazaq_nlp.lexicon import Lexicon


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", type=Path, default=Path("data/processed/kk_reference.txt"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train.csv"))
    ap.add_argument("--out", type=Path, default=Path("data/models/lexicon.json"))
    ap.add_argument("--ru-top", type=int, default=50_000)
    ap.add_argument("--no-chat", action="store_true", help="reference text only (ablation)")
    args = ap.parse_args()

    reference = args.reference.read_text(encoding="utf-8").splitlines()
    chat: list[str] = []
    if not args.no_chat:
        with args.train.open(encoding="utf-8", newline="") as f:
            chat = [row["text"] for row in csv.DictReader(f)]
    ru = {w: word_frequency(w, "ru") for w in top_n_list("ru", args.ru_top)}

    lex = Lexicon.build(reference, chat, ru)
    lex.save(args.out)
    print(
        f"reference lines {len(reference)}, chat messages {len(chat)}, "
        f"kk forms {len(lex.kk)} ({lex.kk_total} tokens), ru words {len(lex.ru)} -> {args.out}"
    )


if __name__ == "__main__":
    main()
