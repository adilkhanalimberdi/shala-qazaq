import pytest

from qazaq_nlp import leave_alone, tokenize


def reason(text: str, word: str) -> str | None:
    tokens = tokenize(text)
    i = next(i for i, t in enumerate(tokens) if t.text == word)
    return leave_alone(tokens, i)


@pytest.mark.parametrize(
    ("text", "word", "expected"),
    [
        ("калай жагдай", "калай", None),
        ("Калай жагдай", "Калай", None),
        ("бугын Айдос келеды", "Айдос", "probably_name"),
        ("келдым. Бугын жок", "Бугын", None),
        ("ок,\nКеттык", "Кеттык", None),
        ("қалай жагдай", "қалай", "has_kazakh_letters"),
        ("го в kaspi", "kaspi", "not_cyrillic"),
        ("ЖОК деды", "ЖОК", "all_caps"),
    ],
)
def test_leave_alone(text: str, word: str, expected: str | None) -> None:
    assert reason(text, word) == expected


def test_non_words_are_left_alone() -> None:
    tokens = tokenize("мен @user")
    assert leave_alone(tokens, 2) == "not_a_word"
