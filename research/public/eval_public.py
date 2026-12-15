"""How good is the keyboard that uses public text only (no chats)? Scored on dev (typos.csv).

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/public/eval_public.py

This is the model a public demo can ship. Writes aggregate numbers to
research/public/results.json (safe for git).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from qazaq_nlp.data import load_typos
from qazaq_nlp.evaluate import evaluate_autocorrect
from qazaq_nlp.keyboard import load_autocorrect


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--out", type=Path, default=Path("research/public/results.json"))
    args = ap.parse_args()

    typos = load_typos(args.data / "processed" / "typos.csv")
    report = evaluate_autocorrect(load_autocorrect(args.data, public_only=True), typos)
    results = {"public model, dev": report.as_dict()}
    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", "utf-8")
    for key in ("accuracy", "precision", "false_change", "top1", "top@3"):
        print(key, results["public model, dev"][key])
    for key, value in report.as_dict().items():
        if ":" in key:
            print(key, value)


if __name__ == "__main__":
    main()
