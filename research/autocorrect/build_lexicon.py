"""Build the word lexicon for autocorrect from local data.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp --group research \
        python research/autocorrect/build_lexicon.py

Inputs (local only): data/processed/kk_reference.txt and data/splits/train_full.csv
(made by research/collect/telegram.py).
Output (local only): data/models/lexicon.json. Prints sizes, never text.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from qazaq_nlp.lexicon import AUTOCORRECT_CHAT_MIN_COUNT, Lexicon


def russian_frequencies(top: int) -> dict[str, float]:
    from wordfreq import top_n_list, word_frequency  # research dependency, imported lazily

    return {w: word_frequency(w, "ru") for w in top_n_list("ru", top)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", type=Path, default=Path("data/processed/kk_reference.txt"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train_full.csv"))
    ap.add_argument("--out", type=Path, default=Path("data/models/lexicon.json"))
    ap.add_argument("--ru-top", type=int, default=50_000)
    ap.add_argument("--ru-freq", type=Path, help="JSON word->frequency instead of wordfreq")
    ap.add_argument("--export-ru", type=Path, help="only write the Russian list and exit")
    ap.add_argument("--no-chat", action="store_true", help="reference text only (ablation)")
    args = ap.parse_args()

    if args.export_ru:
        args.export_ru.write_text(json.dumps(russian_frequencies(args.ru_top), ensure_ascii=False))
        return
    reference = args.reference.read_text(encoding="utf-8").splitlines()
    chat: list[str] = []
    if not args.no_chat:
        with args.train.open(encoding="utf-8", newline="") as f:
            chat = [row["text"] for row in csv.DictReader(f)]
    if args.ru_freq:
        ru = json.loads(args.ru_freq.read_text(encoding="utf-8"))
    else:
        ru = russian_frequencies(args.ru_top)

    lex = Lexicon.build(
        reference,
        chat,
        ru,
        chat_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
        chat_vocab_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
    )
    lex.save(args.out)
    print(
        f"reference lines {len(reference)}, chat messages {len(chat)}, "
        f"kk forms {len(lex.kk)} ({lex.kk_total} tokens), ru words {len(lex.ru)} -> {args.out}"
    )


if __name__ == "__main__":
    main()
