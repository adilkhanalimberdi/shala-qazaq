"""How the program learns words it has not seen: public corpora, stem + ending, YouTube.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/coverage/experiment.py <variant> ...

Every variant is scored on the development data only (see dev_sets.py). Aggregate numbers go to
research/coverage/results.json (safe for git).
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from dev_sets import DevData

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.backoff import Backoff
from qazaq_nlp.lexicon import AUTOCORRECT_CHAT_MIN_COUNT, Lexicon
from qazaq_nlp.morphology import SuffixRestorer
from qazaq_nlp.ngram import NGramModel

# name -> settings; "external": (least count in the public corpora, weight of those counts)
VARIANTS: dict[str, dict] = {
    "current": {},
    "morphology": {"morphology": {}},
    "backoff>=5": {"backoff": 5},
    "backoff>=20": {"backoff": 20},
    "backoff>=5 + morphology": {"backoff": 5, "morphology": {}},
    "backoff>=20 + morphology": {"backoff": 20, "morphology": {}},
    "backoff>=5 + own endings": {"backoff": 5, "morphology": {}, "own_endings": True},
    "backoff>=5 + common endings": {"backoff": 5, "morphology": {"min_stems_per_ending": 100}},
    "external>=20": {"external": (20, 0.0)},
    "external>=5": {"external": (5, 0.0)},
    "external>=50": {"external": (50, 0.0)},
    "external>=20 weighted": {"external": (20, 1.0)},
    "external>=20 + morphology": {"external": (20, 0.0), "morphology": {}},
    "external>=5 + morphology": {"external": (5, 0.0), "morphology": {}},
    "morphology, rare endings": {"morphology": {"min_stems_per_ending": 5}},
    "morphology, common endings": {"morphology": {"min_stems_per_ending": 60}},
}


def add_external(lexicon: Lexicon, path: Path, least: int, weight: float) -> Lexicon:
    """Public corpora forms become known forms. With weight 0 each counts as just seen enough;
    with weight 1 their counts are added, scaled down to the size of our own text."""
    counts: dict[str, int] = json.loads(path.read_text("utf-8"))
    scale = weight * sum(lexicon.kk.values()) / sum(counts.values())
    kk = Counter(lexicon.kk)
    for word, n in counts.items():
        if n >= least:
            kk[word] = max(kk[word], 3) + round(n * scale)
    return Lexicon(kk=kk, ru=lexicon.ru, chat=lexicon.chat)


def build(dev: DevData, settings: dict) -> Autocorrect:
    lexicon = Lexicon.build(
        dev.reference,
        dev.chat,
        dev.ru,
        chat_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
        chat_vocab_min_count=AUTOCORRECT_CHAT_MIN_COUNT,
    )
    if "external" in settings:
        lexicon = add_external(
            lexicon, Path("data/external/kk_words_eval.json"), *settings["external"]
        )
    model = NGramModel(lexicon.vocabulary(), dev.chat + dev.reference)
    forms = Counter(lexicon.kk)
    if "backoff" in settings:
        counts = json.loads(Path("data/external/kk_words_eval.json").read_text("utf-8"))
        big = {w: n for w, n in counts.items() if n >= settings["backoff"]}
        forms.update(big)
    else:
        big = {}
    endings = None
    if "morphology" in settings:
        stems = lexicon.kk if settings.get("own_endings") else forms
        endings = SuffixRestorer(stems, **settings["morphology"])
    backoff = Backoff(big, endings) if big or endings else None
    return Autocorrect(lexicon, dev.slang, language_model=model, backoff=backoff)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("variants", nargs="+", choices=list(VARIANTS), metavar="variant")
    ap.add_argument("--train", default="train_full.csv")
    ap.add_argument("--label", default="", help="added to the variant name in the results")
    ap.add_argument("--out", type=Path, default=Path("research/coverage/results.json"))
    args = ap.parse_args()

    dev = DevData.load(train=args.train)
    for name in args.variants:
        scores = dev.score(build(dev, VARIANTS[name]))
        results = json.loads(args.out.read_text("utf-8")) if args.out.exists() else {}
        results[name + args.label] = scores
        args.out.write_text(json.dumps(results, indent=2) + "\n", "utf-8", newline="\n")
        print(name + args.label, scores, flush=True)


if __name__ == "__main__":
    main()
