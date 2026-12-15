"""How much the keyboard loses when it learns only the common language of the chats.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/share/eval_share.py

A model shown to other people must not give away rare words or phrases of the private chats
(`qazaq_nlp.share`). This builds the keyboard with several thresholds and scores autocorrect on
typos.csv and next-word suggestions on the dev split, against the full model. Development data
only. Writes aggregate numbers to research/share/results.json (safe for git).
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
from pathlib import Path

from qazaq_nlp.data import load_slang, load_typos
from qazaq_nlp.evaluate import evaluate_autocorrect
from qazaq_nlp.keyboard import (
    build_autocorrect,
    build_predictor,
    build_shared,
    read_chat,
    read_messages,
    read_reference,
)
from qazaq_nlp.predict import names
from qazaq_nlp.share import Thresholds

sys.path.insert(0, str(Path(__file__).parents[1] / "predict"))
from eval_predict import score, sentences

AUTOCORRECT_KEYS = ("accuracy", "precision", "false_change", "top1", "top@3")
VARIANTS = {
    "shared: 3 messages, 2 chats": Thresholds(3, True),
    "shared: 5 messages, 2 chats": Thresholds(5, True),
    "shared: 10 messages, 2 chats": Thresholds(10, True),
    "shared: 5 messages, any chat": Thresholds(5, False),
}


def size(autocorrect, predictor) -> dict[str, int]:
    lm, pm = autocorrect.language_model, predictor.model
    return {
        "chat_words": len(autocorrect.lexicon.chat),
        "autocorrect_sequences": len(lm.bigrams) + len(lm.trigrams),
        "prediction_words": len(predictor.words),
        "prediction_sequences": len(pm.bigrams) + len(pm.trigrams),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--public", type=Path, default=Path("data/external/kk_words_eval.json"))
    ap.add_argument("--out", type=Path, default=Path("research/share/results.json"))
    args = ap.parse_args()

    processed, splits = args.data / "processed", args.data / "splits"
    reference = read_reference(processed)
    ru = json.loads((args.data / "models" / "ru_freq.json").read_text("utf-8"))
    slang = load_slang(processed / "slang.csv")
    public = json.loads(args.public.read_text("utf-8"))
    typos = load_typos(processed / "typos.csv")
    dev = sentences(read_messages(splits / "dev.csv"))
    autocorrect_chat = read_chat(splits / "train_full.csv")
    predict_chat = read_chat(splits / "train_kk_youtube.csv")

    def measure(autocorrect, predictor) -> dict:
        report = evaluate_autocorrect(autocorrect, typos).as_dict()
        out = {k: report[k] for k in AUTOCORRECT_KEYS}
        out.update(score(predictor, dev))
        out.update(size(autocorrect, predictor))
        return out

    results = {}
    chat = [m.text for m in autocorrect_chat]
    texts = [m.text for m in predict_chat]
    results["full model (local only)"] = measure(
        build_autocorrect(reference, chat, ru, slang, public),
        build_predictor(reference, texts, ru, names(texts)),
    )
    print("full model (local only)", results["full model (local only)"], flush=True)
    for name, thresholds in VARIANTS.items():
        gc.collect()
        parts = build_shared(
            reference, autocorrect_chat, predict_chat, ru, slang, public, thresholds
        )
        results[name] = measure(*parts)
        print(name, results[name], flush=True)
        del parts

    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
