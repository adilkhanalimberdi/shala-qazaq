"""Word counts from public Kazakh corpora, to know more correct forms.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/corpus/external_words.py

Source: Leipzig Corpora Collection (https://wortschatz.uni-leipzig.de/en/download/Kazakh),
kaz_wikipedia_2021_300K and kaz_newscrawl_2016_1M, CC BY. Unpack the archives into
data/external/. Reads their `*-words.txt` (id, word, count) and writes data/external/kk_words.json
for the keyboard.

It also writes kk_words_eval.json for the evaluations: the reference text is from the same
collection, so the sentences the evaluations hold out are taken out of the counts first.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from qazaq_nlp.alphabet import is_cyrillic_word
from qazaq_nlp.tokenize import words

sys.path.insert(0, str(Path(__file__).parents[1] / "coverage"))

MIN_COUNT = 5


def read_counts(lines: Iterable[str]) -> Counter[str]:
    """Counts of the Cyrillic words, all letter cases together."""
    counts: Counter[str] = Counter()
    for line in lines:
        parts = line.rstrip("\n").split("\t")
        if len(parts) != 3 or not is_cyrillic_word(parts[1]):
            continue
        counts[parts[1].lower()] += int(parts[2])
    return counts


def sentence_key(sentence: str) -> str:
    return " ".join(w.lower() for w in words(sentence))


def held_out_counts(lines: Iterable[str], held_out: set[str]) -> Counter[str]:
    """Word counts of the corpus sentences (id, sentence) that are held out."""
    counts: Counter[str] = Counter()
    for line in lines:
        key = sentence_key(line.split("\t", 1)[-1])
        if key in held_out:
            counts.update(w for w in key.split() if is_cyrillic_word(w))
    return counts


def write(path: Path, counts: Counter[str]) -> None:
    kept = {word: n for word, n in counts.most_common() if n >= MIN_COUNT}
    path.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
    print(f"{len(counts)} words, {len(kept)} seen {MIN_COUNT}+ times -> {path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpora", type=Path, default=Path("data/external"))
    ap.add_argument("--reference", type=Path, default=Path("data/processed/kk_reference.txt"))
    args = ap.parse_args()

    counts: Counter[str] = Counter()
    for path in sorted(args.corpora.glob("*/*-words.txt")):
        with path.open(encoding="utf-8") as f:
            counts += read_counts(f)
        print(f"read {path.name}")
    write(args.corpora / "kk_words.json", counts)

    from dev_sets import held_out_sentences

    reference = args.reference.read_text(encoding="utf-8").splitlines()
    held_out = {sentence_key(s) for s in held_out_sentences(reference)}
    removed: Counter[str] = Counter()
    for path in sorted(args.corpora.glob("*/*-sentences.txt")):
        with path.open(encoding="utf-8") as f:
            removed += held_out_counts(f, held_out)
    print(f"held out: {sum(removed.values())} words of matching sentences taken away")
    write(args.corpora / "kk_words_eval.json", counts - removed)


if __name__ == "__main__":
    main()
