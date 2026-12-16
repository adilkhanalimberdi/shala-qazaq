from collections import Counter

import pytest

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import SlangEntry
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import NGramModel
from qazaq_nlp.predict import Predictor
from qazaq_nlp.profanity import is_profane

SWEAR = [
    # Russian
    "хуй",
    "нахуй",
    "похуй",
    "хуйня",
    "охуеть",
    "хуево",
    "нихуя",
    "пизда",
    "пиздец",
    "пздц",
    "опиздеть",
    "распиздяй",
    "ебать",
    "ёбаный",
    "ебаный",
    "заебал",
    "зайбал",
    "заибал",
    "заибись",
    "наибал",
    "уйбок",
    "йобаный",
    "ёпта",
    "пизь",
    "уебок",
    "выебываться",
    "долбоеб",
    "долбоёб",
    "еблан",
    "бля",
    "бляяя",
    "блять",
    "блядь",
    "бл",
    "ебааа",
    "гребаный",
    "хера",
    "сука",
    "суки",
    "сучка",
    "сукин",
    "мудак",
    "мудила",
    "пидор",
    "пидорас",
    "пидр",
    "залупа",
    "гандон",
    "шлюха",
    "дрочить",
    "херня",
    "нахер",
    "похер",
    # Kazakh, with and without Kazakh letters
    "сік",
    "сігейін",
    "сигейин",
    "сиктир",
    "сигем",
    "ам",
    "амың",
    "амын",
    "амыңды",
    "қотақ",
    "котак",
    "қотағым",
    "көт",
    "көтің",
    "көті",
    "көтке",
    "қаншық",
    "каншык",
    "амы",
]

CLEAN = [
    "хлеб",
    "небо",
    "тебя",
    "себе",
    "мебель",
    "меблированный",
    "хлебать",
    "ребенок",
    "корабля",
    "рубля",
    "блин",
    "тихую",
    "плохую",
    "сухую",
    "страхуй",
    "застраховать",
    "страхуется",
    "худой",
    "хутор",
    "сук",
    "сукно",
    "мудрый",
    "сигнал",
    "сигара",
    "сикх",
    "кот",
    "котик",
    "көтер",
    "көтеру",
    "ебін",
    "ебі",
    "ебедейсіз",
    "амин",
    "аман",
    "адам",
    "мандарин",
    "мандат",
    "херес",
    "херсон",
    "шумахер",
    "учеба",
    "неба",
    "қотан",
    "қотыр",
    "көтібар",
    "қанша",
    "америка",
    "амал",
    "сигарета",
    "персик",
    "трусики",
    "требует",
    "қалай",
    "керек",
    "сіз",
    "сіңір",
    "сенің",
    "калай",
    "наиболее",
    "наибольший",
    "прибавил",
    "прибалтика",
    "шайба",
    "ойбай",
    "айбалта",
    "ибалы",
    "жайбарақат",
    "либо",
    "ошибаться",
    "епископ",
    "ептеп",
]


@pytest.mark.parametrize("word", SWEAR)
def test_swear_words_are_caught(word: str) -> None:
    assert is_profane(word)
    assert is_profane(word.capitalize())


@pytest.mark.parametrize("word", CLEAN)
def test_ordinary_words_are_not(word: str) -> None:
    assert not is_profane(word)


def test_prediction_never_offers_a_swear_word() -> None:
    unigram = {"сука": 0.5, "сусын": 0.2, "қалай": 0.3}
    predictor = Predictor(NGramModel(unigram, ["қалай сука", "қалай сусын"]))
    assert predictor.complete([], "су", 3) == ["сусын"]
    assert "сука" not in predictor.next_words(["қалай"], 3)


def test_autocorrect_never_puts_in_a_swear_word() -> None:
    lexicon = Lexicon(
        kk=Counter({"сігейін": 500, "сенің": 400, "және": 100000}),
        ru={"сука": 1e-3, "сутки": 1e-4},
    )
    slang = {"пздц": SlangEntry("пздц", "пиздец", "ru")}
    ac = Autocorrect(lexicon, slang)
    assert ac.correct("сигейин", ["және"]) == "сигейин"  # typed as is, not restored
    assert ac.correct("сукк", []) != "сука"
    assert "сука" not in ac.suggest("сукк", [])
    assert "пиздец" not in ac.suggest("пздц", [])
    assert ac.correct("сука", []) == "сука"  # a typed swear word is left alone
