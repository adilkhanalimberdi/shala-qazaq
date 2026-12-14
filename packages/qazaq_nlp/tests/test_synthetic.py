import random

from qazaq_nlp.evaluate import category
from qazaq_nlp.synthetic import (
    make_pairs,
    no_kazakh_letters,
    no_kazakh_letters_chat,
    random_typo,
)


def test_letter_rules() -> None:
    assert no_kazakh_letters("бізге") == "бизге"
    assert no_kazakh_letters_chat("бізге") == "бызге"


def test_typo_changes_long_words_only_and_is_reproducible() -> None:
    always = random_typo(random.Random(1), rate=1.0)  # noqa: S311
    assert always("кел") == "кел"
    changed = [always("мектепке") for _ in range(50)]
    assert all(word != "мектепке" and abs(len(word) - 8) <= 1 for word in changed)
    again = random_typo(random.Random(1), rate=1.0)  # noqa: S311
    assert [again("мектепке") for _ in range(50)] == changed


def test_pairs_keep_the_typed_context() -> None:
    pairs = make_pairs(["Бізге 2 кітап керек, ok."], no_kazakh_letters)
    assert [(p.typed, p.correct) for p in pairs] == [
        ("бизге", "бізге"),
        ("китап", "кітап"),
        ("керек", "керек"),
    ]
    assert pairs[2].context == "бизге китап керек"
    assert [category(p) for p in pairs] == ["kazakh_letters", "kazakh_letters", "no_error"]
