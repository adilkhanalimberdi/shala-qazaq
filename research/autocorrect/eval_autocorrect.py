"""Score autocorrect variants on typos.csv.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/autocorrect/eval_autocorrect.py

v2 ranks spelling suggestions by weighted distance, v3 by the n-gram language model, v4 adds
the back-off word list and the stem + ending restoration (research/coverage), v5 also replaces
an unknown word by its best suggestion when that is one edit away (two edits: an ablation).

Writes aggregate numbers to research/autocorrect/results.json (safe for git) and the list of
mistakes to data/reports/autocorrect_errors.csv (local only: it contains corpus words).
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import load_slang, load_typos
from qazaq_nlp.evaluate import Identity, NearestWord, evaluate_autocorrect
from qazaq_nlp.keyboard import TYPO_FIX_EDITS, build_backoff
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import NGramModel


def load_texts(data: Path, train: Path) -> list[str]:
    """Messages of the chat train split plus the Kazakh reference sentences."""
    with train.open(encoding="utf-8", newline="") as f:
        chat = [row["text"] for row in csv.DictReader(f)]
    return chat + (data / "kk_reference.txt").read_text(encoding="utf-8").splitlines()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--train", type=Path, default=Path("data/splits/train_full.csv"))
    ap.add_argument("--lexicon", type=Path, default=Path("data/models/lexicon.json"))
    ap.add_argument("--public", type=Path, default=Path("data/external/kk_words_eval.json"))
    ap.add_argument("--extra-lexicon", action="append", default=[], help="name=path, ablation")
    ap.add_argument("--out", type=Path, default=Path("research/autocorrect/results.json"))
    ap.add_argument("--errors", type=Path, default=Path("data/reports/autocorrect_errors.csv"))
    args = ap.parse_args()

    typos = load_typos(args.data / "typos.csv")
    slang = load_slang(args.data / "slang.csv")
    lex = Lexicon.load(args.lexicon)

    model = NGramModel(lex.vocabulary(), load_texts(args.data, args.train))
    v2 = {"suggest_shortlist": 40}
    restore_only = {"use_partial": False, "use_spell": False}
    loose = {"spell_max_distance": 1.0, "spell_gap": 0.3}
    systems = {
        "M0 identity": Identity(),
        "B1 nearest word": NearestWord(lex.vocabulary()),
        "v1 restore": Autocorrect(lex, slang, **restore_only),
        "v1 + partial": Autocorrect(lex, slang, use_spell=False),
        "v2 strict": Autocorrect(lex, slang, **v2),
        "v2 loose": Autocorrect(lex, slang, **v2, **loose),
        "v2 spell suggest only": Autocorrect(lex, slang, spell_max_distance=0.0, **v2),
        "v2 loose, no context": Autocorrect(lex, slang, use_context=False, **v2, **loose),
        "v2 loose + letter model": Autocorrect(lex, slang, use_letters=True, **v2, **loose),
        "v2 strict, no context": Autocorrect(lex, slang, use_context=False, **v2),
        "v2 strict + letter model": Autocorrect(lex, slang, use_letters=True, **v2),
        "v3 lm ranking": Autocorrect(lex, slang, language_model=model),
    }
    public = json.loads(args.public.read_text("utf-8"))
    backoff = build_backoff(lex, public)
    systems["v4 back-off"] = Autocorrect(lex, slang, language_model=model, backoff=backoff)
    systems["v5 one-edit fix (default)"] = Autocorrect(
        lex, slang, language_model=model, backoff=backoff, fix_edits=TYPO_FIX_EDITS
    )
    systems["v5, two edits"] = Autocorrect(
        lex, slang, language_model=model, backoff=backoff, fix_edits=2
    )
    for margin in (0.0, 0.5, 2.0):
        systems[f"v2 strict margin={margin}"] = Autocorrect(lex, slang, margin=margin, **v2)
    for spec in args.extra_lexicon:
        name, path = spec.split("=", 1)
        systems[f"v2 strict lexicon={name}"] = Autocorrect(Lexicon.load(Path(path)), slang, **v2)

    results = {}
    for name, system in systems.items():
        rep = evaluate_autocorrect(system, typos)
        results[name] = rep.as_dict()
        if name == "v5 one-edit fix (default)":
            args.errors.parent.mkdir(parents=True, exist_ok=True)
            with args.errors.open("w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["typed", "correct", "got"])
                w.writerows(rep.errors)

    args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    cols = ["accuracy", "precision", "changed", "fixed", "false_change"]
    cols += ["top1", "top@3", "suggest@3"]
    cols += ["kazakh_letters:ok", "typo:ok"]
    cols += ["slang:ok", "slang_keep:ok"]
    print(f"{'system':24}" + "".join(f"{c.split(':')[0][:13]:>14}" for c in cols))
    for name, r in results.items():
        print(f"{name:24}" + "".join(f"{r.get(c, 0):>14}" for c in cols))


if __name__ == "__main__":
    main()
