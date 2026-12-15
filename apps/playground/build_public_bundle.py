"""Collect everything a public copy of the page needs into one folder (default dist/public-space).

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python apps/playground/build_public_bundle.py

The folder is a Docker app for Hugging Face Spaces (`sdk: docker`), and runs anywhere else that
runs a Dockerfile. It holds public text only: no chat, no survey answer, no model made from
them. The script refuses to copy anything outside its fixed list. Nothing is uploaded here.
"""

from __future__ import annotations

import argparse
import gzip
import shutil
from pathlib import Path

ROOT = Path(__file__).parents[2]

DOCKERFILE = """FROM python:3.13.1-slim
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app/packages/qazaq_nlp/src
WORKDIR /app
COPY . .
RUN useradd --create-home --uid 1000 app
USER app
EXPOSE 7860
CMD ["python", "app/server.py", "--public", "--data", "/app/data", "--host", "0.0.0.0", \\
     "--port", "7860", "--allow-host", ".hf.space"]
"""

README = """---
title: Shala Qazaq
emoji: ⌨️
sdk: docker
app_port: 7860
pinned: false
---

# Shala Qazaq

A keyboard helper for mixed Kazakh-Russian chat text. Type a word and press space: Kazakh letters
come back (`калай` becomes `қалай`), clear typos are fixed, slang is left alone. Every behaviour
has a switch.

This is a demo built from public text only. It does not use anyone's chats, so it is weaker on
chat typos than the project's own model. It stores nothing: the text you type is processed in
memory and not logged.

Course project, INF 376 NLP, SDU. Counts, n-grams, TF-IDF and edit distance, no neural networks.

## Data

- Kazakh Wikipedia sentences and word counts from the Wikipedia 2021 and news 2016 corpora of the
  [Leipzig Corpora Collection](https://wortschatz.uni-leipzig.de/en/usage), licensed CC BY.
  D. Goldhahn, T. Eckart, U. Quasthoff, "Building Large Monolingual Dictionaries at the Leipzig
  Corpora Collection: From 100 to 200 Languages", LREC 2012.
- Russian word frequencies from the `wordfreq` library.
- A short list of chat abbreviations written by the team.
- Font: Inter, SIL Open Font License (`app/static/fonts/LICENSE`).
"""

PIECES = (
    ("data/models/ru_freq.json", "data/models/ru_freq.json"),
    ("data/external/kk_words.json", "data/external/kk_words.json"),
    ("data/processed/slang.csv", "data/processed/slang.csv"),
)


def copy_tree(source: Path, target: Path) -> None:
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "dist" / "public-space")
    args = ap.parse_args()
    out: Path = args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    app = ROOT / "apps" / "playground"
    (out / "app").mkdir()
    for name in ("server.py", "engine.py"):
        shutil.copy(app / name, out / "app" / name)
    copy_tree(app / "static", out / "app" / "static")
    copy_tree(ROOT / "packages" / "qazaq_nlp" / "src", out / "packages" / "qazaq_nlp" / "src")

    for source, target in PIECES:
        (out / target).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "data" / source.removeprefix("data/"), out / target)
    reference = ROOT / "data" / "processed" / "kk_reference.txt"
    with (
        reference.open("rb") as src,
        gzip.open(out / "data/processed/kk_reference.txt.gz", "wb") as dst,
    ):
        shutil.copyfileobj(src, dst)

    (out / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8", newline="\n")
    (out / "README.md").write_text(README, encoding="utf-8", newline="\n")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out}: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
