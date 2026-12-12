"""Split the team corpus into train/dev/test by whole chat, video or post.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/data/make_split.py

Reads data/processed/{corpus,typos}.csv, writes data/splits/{train,dev,test}.csv (not in git)
and research/data/split_manifest.json (group ids and counts only, no text).
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from qazaq_nlp.data import (
    SPLITS,
    drop_test_contexts,
    load_corpus,
    load_typos,
    split_messages,
)

FIELDS = ("source", "chat_id", "message_id", "user_id", "date", "text")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--out", type=Path, default=Path("data/splits"))
    ap.add_argument("--manifest", type=Path, default=Path("research/data/split_manifest.json"))
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()

    messages = load_corpus(args.data / "corpus.csv")
    typos = load_typos(args.data / "typos.csv")
    splits, assignment = split_messages(messages, seed=args.seed)

    before = len(splits["train"])
    splits["train"] = drop_test_contexts(splits["train"], typos)
    leaked = before - len(splits["train"])

    args.out.mkdir(parents=True, exist_ok=True)
    for name in SPLITS:
        with (args.out / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(FIELDS)
            for m in splits[name]:
                w.writerow([getattr(m, k) for k in FIELDS])

    sizes = Counter(m.group for m in messages)
    table = {
        name: {
            src: sum(1 for m in splits[name] if m.source == src)
            for src in sorted({m.source for m in messages})
        }
        for name in SPLITS
    }
    manifest = {
        "seed": args.seed,
        "total_messages": len(messages),
        "removed_from_train_typos_context": leaked,
        "messages": table,
        "groups": {g: {"split": assignment[g], "messages": sizes[g]} for g in sorted(sizes)},
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    total = len(messages)
    print(f"total {total}, removed from train (typos context): {leaked}")
    for name in SPLITS:
        n = len(splits[name])
        print(f"{name:5} {n:6} ({n / total:.1%})  {table[name]}")


if __name__ == "__main__":
    main()
