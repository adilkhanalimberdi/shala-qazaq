import pytest

from qazaq_nlp.ngram import FLOOR, NGramModel, rank

UNIGRAM = {"үйге": 0.2, "келдім": 0.1, "бардым": 0.1, "кеш": 0.05}
TEXTS = ["үйге келдім", "кеш келдім", "мектепке бардым"]


def test_context_changes_the_order() -> None:
    model = NGramModel(UNIGRAM, TEXTS)
    assert model.prob("келдім", ["үйге"]) > model.prob("бардым", ["үйге"])
    assert model.prob("бардым", ["мектепке"]) > model.prob("келдім", ["мектепке"])


def test_interpolation_of_three_orders() -> None:
    model = NGramModel(UNIGRAM, TEXTS)
    # At the start of a message "үйге" is one of 3 first words, for both bigram and trigram.
    assert model.prob("үйге") == pytest.approx(0.1 * 0.2 + 0.3 / 3 + 0.6 / 3)


def test_unseen_context_falls_back_to_unigram() -> None:
    model = NGramModel(UNIGRAM, TEXTS)
    assert model.prob("Үйге", ["ана", "жаққа,"]) == pytest.approx(0.1 * 0.2)
    assert model.prob("белгісіз", ["ана", "жаққа"]) == FLOOR


def test_rank_weighs_context_against_distance() -> None:
    model = NGramModel(UNIGRAM, TEXTS)
    candidates = ["бардым", "келдім"]
    assert rank("клдім", candidates, ["үйге"], model) == ["келдім", "бардым"]
    # A heavy channel weight leaves only the distance, a zero one only the context.
    assert rank("бардм", candidates, ["үйге"], model, channel_weight=50)[0] == "бардым"
    assert rank("бардм", candidates, ["үйге"], model, channel_weight=0)[0] == "келдім"
