import pytest

from qazaq_nlp.spell import SpellIndex, distance


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("калай", "калай", 0.0),
        ("калай", "қалай", 0.2),  # Kazakh letter vs. stand-in
        ("керк", "керек", 0.6),  # dropped vowel
        ("простт", "просто", 0.6),  # т is next to о on the keyboard
        ("кеерк", "керек", 0.5),  # swapped letters
        ("бзр", "базар", 1.2),  # two dropped vowels
    ],
)
def test_distance(a: str, b: str, expected: float) -> None:
    assert distance(a, b) == pytest.approx(expected)


def test_retrieval_and_ranking() -> None:
    idx = SpellIndex({"керек": 1e-3, "керемет": 1e-4, "кетті": 1e-4, "сабақ": 1e-3})
    assert idx.candidates("керк")[0][0] == "керек"
    assert idx.candidates("керек") == [] or idx.candidates("керек")[0][0] != "керек"
