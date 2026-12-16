from collections.abc import Sequence

from qazaq_nlp.data import TypoPair
from qazaq_nlp.evaluate import (
    Identity,
    NearestWord,
    category,
    evaluate_autocorrect,
    evaluate_ksr,
    evaluate_next_word,
    keystrokes_for_word,
    levenshtein,
)

PAIRS = [
    TypoPair("калай", "қалай", False, "сәлем калай"),
    TypoPair("бызге", "бізге", False, "бызге керек"),
    TypoPair("керек", "керек", False, "бызге керек"),
    TypoPair("пж", "пожалуйста", True, "пж кел"),
    TypoPair("првиет", "привет", False, "првиет"),
]


def test_category() -> None:
    assert [category(p) for p in PAIRS] == [
        "kazakh_letters",
        "kazakh_letters",
        "no_error",
        "slang",
        "typo",
    ]


def test_identity_baseline() -> None:
    rep = evaluate_autocorrect(Identity(), PAIRS).as_dict()
    assert rep["fixed"] == 0.0
    assert rep["false_change"] == 0.0
    assert rep["accuracy"] == 0.2  # only the already-correct word


class Table:
    """Toy corrector: a fixed lookup plus suggestions."""

    def __init__(self, fixes: dict[str, str], hints: dict[str, list[str]]) -> None:
        self.fixes, self.hints = fixes, hints

    def correct(self, word: str, left: Sequence[str]) -> str:
        return self.fixes.get(word, word)

    def suggest(self, word: str, left: Sequence[str], k: int) -> list[str]:
        return self.hints.get(word, [])[:k]


def test_scores_and_style_rule() -> None:
    system = Table(
        fixes={"калай": "қалай", "керек": "кірек", "пж": "пожалуйста"},
        hints={"бызге": ["бізге"], "пж": ["пожалуйста"]},
    )
    rep = evaluate_autocorrect(system, PAIRS)
    d = rep.as_dict()
    assert d["fixed"] == round(1 / 3, 4)  # калай fixed; бызге only suggested; првиет missed
    assert d["false_change"] == 1.0  # керек was broken
    assert d["slang:ok"] == 0.0  # пж replaced silently: against the style rule
    assert d["suggest@3"] == 0.75  # калай, бызге, пж yes; првиет no
    assert ("керек", "керек", "кірек") in rep.errors
    assert d["changed"] == 3  # калай (right), керек (wrong), пж (counts: replaced slang)
    assert d["precision"] == round(2 / 3, 4)


def test_next_word() -> None:
    def predict(left: Sequence[str], k: int) -> list[str]:
        return {"сәлем": ["қалайсың", "бауырым"]}.get(left[-1], [])[:k]

    got = evaluate_next_word(predict, [["сәлем", "бауырым"], ["сәлем", "қалайсың"]])
    assert got == {"positions": 2, "top1": 0.5, "top3": 1.0}


def test_keystrokes() -> None:
    vocab = ["қалайсың", "қазір", "керек"]

    def complete(left: Sequence[str], prefix: str, k: int) -> list[str]:
        return [w for w in vocab if w.startswith(prefix)][:k]

    vocab.extend(["кетті", "келді"])
    # Empty prefix: top-3 is қалайсың, қазір, керек, so "керек" takes a single tap.
    assert keystrokes_for_word(complete, [], "керек") == 1
    # "кетті": not in top-3 for "", but "к" gives керек, кетті, келді (қ is another letter).
    assert keystrokes_for_word(complete, [], "кетті") == 2
    assert keystrokes_for_word(complete, [], "жоқ") == 3  # never suggested: type it all
    assert evaluate_ksr(complete, [["кетті"]]) == {"letters": 5, "ksr": 0.6}


def test_slang_synonym_is_kept() -> None:
    from qazaq_nlp.evaluate import category

    assert category(TypoPair("кринж", "стыдно", True, "")) == "slang_keep"
    assert category(TypoPair("отти", "өтті", True, "")) == "kazakh_letters"
    assert category(TypoPair("адемі", "әдемі", False, "")) == "kazakh_letters"
    rep = evaluate_autocorrect(Identity(), [TypoPair("кринж", "стыдно", True, "")]).as_dict()
    assert rep["accuracy"] == 1.0


def test_levenshtein() -> None:
    assert levenshtein("калай", "қалай") == 1
    assert levenshtein("првиет", "привет") == 2  # a swap costs two plain edits
    assert levenshtein("", "кел") == 3
    assert levenshtein("абвгд", "еёжзи", limit=1) > 1


def test_nearest_word_baseline() -> None:
    baseline = NearestWord({"қалай": 0.2, "малай": 0.1, "керек": 0.5, "келеді": 0.3})
    assert baseline.suggest("калай", [], 2) == ["қалай", "малай"]  # tie: the frequent one first
    assert baseline.suggest("Калай", [], 1) == ["Қалай"]
    assert baseline.correct("керек", []) == "керек"  # known word is kept
    assert baseline.correct("керк", []) == "керек"
    assert baseline.correct("ok", []) == "ok"


def test_ranking_metrics_count_only_misspelled_words() -> None:
    system = Table(
        fixes={"калай": "қалай"},
        hints={"бызге": ["быз", "бізге"], "пж": ["пожалуйста"]},
    )
    report = evaluate_autocorrect(system, PAIRS).as_dict()
    assert report["misspelled"] == 4  # the already correct "керек" is not ranked
    assert report["top1"] == 0.5  # калай, пж
    assert report["top@3"] == 0.75  # plus бызге in second place
    assert report["kazakh_letters:top1"] == 0.5
    assert report["typo:top@3"] == 0.0
