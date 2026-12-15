"""Sort the final system's mistakes on the test set into groups, counts only.

Usage (from the repo root), after final_test.py:
    uv run --project packages/qazaq_nlp python research/final/error_groups.py

The test was already used once; this only explains its result and changes no setting. For every
wrong word it finds which rule made the change, or why the right form was missed. Writes counts
to research/final/error_groups.json (safe for git). Prints no word.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from qazaq_nlp.alphabet import has_kazakh_letters
from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import TypoPair, load_slang, load_typos
from qazaq_nlp.evaluate import category, left_context
from qazaq_nlp.keyboard import (
    TYPO_FIX_EDITS,
    build_autocorrect,
    read_messages,
    read_public_counts,
)


def changed_by(keyboard: Autocorrect, word: str, left: list[str]) -> str:
    """The rule that changed `word`, in the order `Autocorrect.correct` tries them."""
    if keyboard._restore(word, left):
        return "partial letters" if has_kazakh_letters(word.lower()) else "kazakh letters"
    if keyboard._spell(word):
        return "strict typo rule"
    return "one-edit rule"


def group(keyboard: Autocorrect, pair: TypoPair) -> str | None:
    """Why the final system got this word wrong, or None when it got it right."""
    left = left_context(pair)
    got = keyboard.correct(pair.typed, left).lower()
    typed, correct = pair.typed.lower(), pair.correct.lower()
    kind = category(pair)
    if kind in ("no_error", "slang_keep"):
        if got == typed:
            return None
        return f"{kind}: changed by the {changed_by(keyboard, pair.typed, left)}"
    suggestions = [s.lower() for s in keyboard.suggest(pair.typed, left, 3)]
    if kind == "slang":
        if got == typed and correct in suggestions:
            return None
        return "slang: full form not in our list" if typed not in keyboard.slang else "slang: other"
    if got == correct:
        return None
    if got != typed:
        return f"{kind}: changed to a wrong word by the {changed_by(keyboard, pair.typed, left)}"
    if not keyboard.known(correct) and not (keyboard.backoff and keyboard.backoff.knows(correct)):
        return f"{kind}: right form unknown to every list"
    if correct in suggestions:
        return f"{kind}: right form suggested, not replaced"
    return f"{kind}: right form known, not among the suggestions"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--test", type=Path, default=Path("data/processed/test_typos.csv"))
    ap.add_argument("--out", type=Path, default=Path("research/final/error_groups.json"))
    args = ap.parse_args()

    processed = args.data / "processed"
    keyboard = build_autocorrect(
        (processed / "kk_reference.txt").read_text("utf-8").splitlines(),
        read_messages(args.data / "splits" / "train_full.csv"),
        json.loads((args.data / "models" / "ru_freq.json").read_text("utf-8")),
        load_slang(processed / "slang.csv"),
        read_public_counts(args.data),
        fix_edits=TYPO_FIX_EDITS,  # v5, the system this test was run for
    )
    pairs = load_typos(args.test)
    groups = Counter(g for pair in pairs if (g := group(keyboard, pair)))
    words_known = Counter(
        "known" if keyboard.known(p.typed) or keyboard.backoff.knows(p.typed) else "unknown"
        for p in pairs
        if category(p) == "no_error"
    )
    result = {
        "errors": sum(groups.values()),
        "groups": dict(groups.most_common()),
        "correct words in the test, known to the keyboard or not": dict(words_known),
    }
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
