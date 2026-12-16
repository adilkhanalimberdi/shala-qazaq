"""Train chats plus the collected YouTube comments, as one train file.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/collect/merge.py

Writes data/splits/train_all.csv. A comment is dropped when the same text is already in the
chats or in the comments, or when it is a longer text that also stands in dev or test. Prints
counts, never text.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Sequence
from pathlib import Path

from telegram import long_texts

from qazaq_nlp.alphabet import has_kazakh_letters
from qazaq_nlp.data import Message, drop_test_contexts, load_corpus, load_typos


def add_comments(
    train: Sequence[Message], comments: Sequence[Message], held_out: set[str]
) -> list[Message]:
    """`train` followed by the comments that add something new. `held_out`: lowercase texts."""
    seen = {m.text.lower() for m in train if len(m.text.split()) >= 4}
    out = list(train)
    for comment in comments:
        text = comment.text.lower()
        if text in seen or text in held_out:
            continue
        seen.add(text)
        out.append(comment)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--splits", type=Path, default=Path("data/splits"))
    ap.add_argument("--comments", type=Path, default=Path("data/collected/youtube.csv"))
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--kazakh-only", action="store_true", help="only comments with Kazakh letters")
    ap.add_argument("--out", type=Path, default=Path("data/splits/train_all.csv"))
    args = ap.parse_args()

    train = load_corpus(args.splits / "train_full.csv")
    comments = load_corpus(args.comments)
    if args.kazakh_only:
        comments = [m for m in comments if has_kazakh_letters(m.text)]
    held = long_texts(load_corpus(args.splits / "dev.csv") + load_corpus(args.splits / "test.csv"))
    merged = drop_test_contexts(
        add_comments(train, comments, held), load_typos(args.data / "typos.csv")
    )
    path = args.out
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "chat_id", "message_id", "user_id", "date", "text"])
        for m in merged:
            writer.writerow([m.source, m.chat_id, m.message_id, m.user_id, m.date, m.text])
    added = sum(m.source == "youtube" for m in merged)
    print(
        f"chats {len(train)}, comments {len(comments)}, added {added}, "
        f"dropped {len(comments) - added}, total {len(merged)} -> {path}"
    )


if __name__ == "__main__":
    main()
