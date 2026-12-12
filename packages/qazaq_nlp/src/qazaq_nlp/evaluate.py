"""Shared metrics, so every model is measured the same way.

Autocorrect (on labelled pairs typed → correct):
- fixed:        share of wrong words the system turns into the correct form
- false_change: share of already-correct words the system changes (the most annoying error)
- accuracy:     share of all words that end up correct
- suggest@k:    share of wrong words whose correct form is among the top-k suggestions
- precision:    of all words the system changed, the share changed to the correct form

Slang abbreviations are scored only by suggest@k: by design autocorrect keeps the user's
style and offers `крч → короче` as a suggestion instead of replacing it. Slang rows whose
"correct" form is a synonym or translation (`кринж → стыдно`) are expected to stay unchanged.

Next word and completion (on held-out messages):
- top1 / top3:  the next word is the first / among the first three suggestions
- ksr:          keystroke saving rate when the user taps a suggestion as soon as it appears
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .alphabet import skeleton
from .data import TypoPair
from .slang import is_abbreviation


class Corrector(Protocol):
    def correct(self, word: str, left: Sequence[str]) -> str: ...

    def suggest(self, word: str, left: Sequence[str], k: int) -> list[str]: ...


class Identity:
    """Baseline M0: never changes anything, suggests nothing."""

    def correct(self, word: str, left: Sequence[str]) -> str:
        return word

    def suggest(self, word: str, left: Sequence[str], k: int) -> list[str]:
        return []


def category(pair: TypoPair) -> str:
    """no_error, kazakh_letters (also when some Kazakh letters were typed), slang (an
    abbreviation: expect a suggestion), slang_keep (a synonym or translation: by our style
    rule expect the word unchanged), typo."""
    typed, correct = pair.typed.lower(), pair.correct.lower()
    if typed == correct:
        return "no_error"
    if skeleton(correct) == skeleton(typed) or skeleton(correct, chat=True) == skeleton(typed):
        return "kazakh_letters"
    if pair.is_slang:
        return "slang" if is_abbreviation(typed, correct) else "slang_keep"
    return "typo"


@dataclass
class Score:
    n: int = 0
    hits: int = 0

    @property
    def rate(self) -> float:
        return self.hits / self.n if self.n else 0.0

    def add(self, hit: bool) -> None:
        self.n += 1
        self.hits += hit


@dataclass
class AutocorrectReport:
    by_category: dict[str, Score] = field(default_factory=dict)
    fixed: Score = field(default_factory=Score)
    false_change: Score = field(default_factory=Score)
    accuracy: Score = field(default_factory=Score)
    suggest_at_k: Score = field(default_factory=Score)
    changes: Score = field(default_factory=Score)
    k: int = 3
    errors: list[tuple[str, str, str]] = field(default_factory=list)  # typed, correct, got

    def as_dict(self) -> dict[str, float | int]:
        out: dict[str, float | int] = {
            "pairs": self.accuracy.n,
            "accuracy": round(self.accuracy.rate, 4),
            "fixed": round(self.fixed.rate, 4),
            "false_change": round(self.false_change.rate, 4),
            f"suggest@{self.k}": round(self.suggest_at_k.rate, 4),
            "changed": self.changes.n,
            "precision": round(self.changes.rate, 4),
        }
        for name, s in sorted(self.by_category.items()):
            out[f"{name}:n"] = s.n
            out[f"{name}:ok"] = round(s.rate, 4)
        return out


def _left_context(pair: TypoPair) -> list[str]:
    """Words before `typed` in its context message (empty when not found)."""
    words = pair.context.split()
    lowered = [w.lower().strip(".,!?;:") for w in words]
    target = pair.typed.lower()
    return words[: lowered.index(target)] if target in lowered else []


def evaluate_autocorrect(
    system: Corrector, pairs: Iterable[TypoPair], k: int = 3
) -> AutocorrectReport:
    rep = AutocorrectReport(k=k)
    for pair in pairs:
        cat = category(pair)
        left = _left_context(pair)
        got = system.correct(pair.typed, left)
        suggestions = [s.lower() for s in system.suggest(pair.typed, left, k)][:k]
        correct = pair.correct.lower()
        in_suggestions = correct in suggestions

        if cat == "slang":
            ok = got.lower() == pair.typed.lower() and in_suggestions
            rep.suggest_at_k.add(in_suggestions)
        elif cat == "no_error":
            ok = got.lower() == correct
            rep.false_change.add(not ok)
        elif cat == "slang_keep":
            ok = got.lower() == pair.typed.lower()
        else:
            ok = got.lower() == correct
            rep.fixed.add(ok)
            rep.suggest_at_k.add(ok or in_suggestions)

        if got.lower() != pair.typed.lower():
            rep.changes.add(got.lower() == correct)
        rep.accuracy.add(ok)
        rep.by_category.setdefault(cat, Score()).add(ok)
        if not ok:
            rep.errors.append((pair.typed, pair.correct, got))
    return rep


# Next word and completion ------------------------------------------------------------

NextWord = Callable[[Sequence[str], int], list[str]]  # (left words, k) -> next words
Complete = Callable[[Sequence[str], str, int], list[str]]  # (left words, prefix, k) -> words


def evaluate_next_word(predict: NextWord, sentences: Iterable[Sequence[str]]) -> dict[str, float]:
    top1, top3 = Score(), Score()
    for words in sentences:
        for i in range(1, len(words)):
            guesses = [g.lower() for g in predict(words[:i], 3)]
            target = words[i].lower()
            top1.add(bool(guesses) and guesses[0] == target)
            top3.add(target in guesses[:3])
    return {"positions": top1.n, "top1": round(top1.rate, 4), "top3": round(top3.rate, 4)}


def keystrokes_for_word(complete: Complete, left: Sequence[str], word: str, k: int = 3) -> int:
    """Keys pressed to enter `word`: type letters until it shows up in the top-k, then one tap."""
    for typed in range(len(word)):
        options = [o.lower() for o in complete(left, word[:typed], k)][:k]
        if word.lower() in options:
            return typed + 1
    return len(word)


def evaluate_ksr(complete: Complete, sentences: Iterable[Sequence[str]], k: int = 3) -> dict:
    """Keystroke saving rate: 1 - pressed / letters. Spaces are not counted."""
    letters = pressed = 0
    for words in sentences:
        for i, w in enumerate(words):
            letters += len(w)
            pressed += keystrokes_for_word(complete, words[:i], w, k)
    return {"letters": letters, "ksr": round(1 - pressed / letters, 4) if letters else 0.0}
