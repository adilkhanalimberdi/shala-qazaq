import pytest

from qazaq_nlp import has_kazakh_letters, is_cyrillic_word, match_case, skeleton


@pytest.mark.parametrize(
    ("word", "chat", "expected"),
    [
        ("қалай", False, "калай"),
        ("менің", False, "менин"),
        ("бізге", True, "бызге"),
        ("ҚАЗАҚСТАН", False, "казакстан"),
        ("әңгіме", False, "ангиме"),
        ("ұлы", False, "улы"),
        ("үй", False, "уй"),
        ("короче", False, "короче"),
    ],
)
def test_skeleton(word: str, chat: bool, expected: str) -> None:
    assert skeleton(word, chat=chat) == expected


def test_kazakh_letters() -> None:
    assert has_kazakh_letters("қалай")
    assert not has_kazakh_letters("калай")


@pytest.mark.parametrize(
    ("word", "expected"),
    [("калай", True), ("қалай", True), ("кто-то", True), ("hello", False), ("приветhi", False)],
)
def test_is_cyrillic_word(word: str, expected: bool) -> None:
    assert is_cyrillic_word(word) is expected


@pytest.mark.parametrize(
    ("source", "target", "expected"),
    [("калай", "қалай", "қалай"), ("Калай", "қалай", "Қалай"), ("КАЛАЙ", "қалай", "ҚАЛАЙ")],
)
def test_match_case(source: str, target: str, expected: str) -> None:
    assert match_case(source, target) == expected
