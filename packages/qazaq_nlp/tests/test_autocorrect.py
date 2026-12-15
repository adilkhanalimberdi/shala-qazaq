import copy
from collections import Counter

import pytest

from qazaq_nlp.autocorrect import Autocorrect, is_abbreviation
from qazaq_nlp.data import SlangEntry
from qazaq_nlp.lexicon import Lexicon


@pytest.fixture(scope="module")
def ac() -> Autocorrect:
    kk = Counter(
        {
            "қалай": 500,
            "менің": 400,
            "бізге": 300,
            "керек": 300,
            "оң": 1000,
            "он": 10,
            "және": 100000,  # makes relative frequencies realistic
            "жақсы": 300,
            "бала": 200,
            "сабақ": 200,
            "қазақ": 200,
            "ақ": 100,
            "жақ": 100,
            "тақ": 30,
            "қақ": 5,
            "бүгін": 300,
        }
    )
    ru = {"как": 3e-3, "он": 4e-3, "так": 2e-3, "из": 4e-3, "привет": 1e-4, "короче": 5e-5}
    slang = {
        "крч": SlangEntry("крч", "короче", "ru"),
        "кринж": SlangEntry("кринж", "стыдно", "mixed"),
        "барам": SlangEntry("барам", "барамын", "kk"),
    }
    return Autocorrect(Lexicon(kk=kk, ru=ru), slang)


@pytest.mark.parametrize(
    ("left", "word", "expected"),
    [
        ([], "калай", "қалай"),
        ([], "Калай", "Қалай"),
        (["сәлем"], "менин", "менің"),
        ([], "бызге", "бізге"),  # chat variant: і typed as ы
        ([], "бала", "бала"),  # a Kazakh word without special letters
        ([], "как", "как"),  # Russian
        (["привет", "как"], "он", "он"),  # Russian context
        (["бүгін", "қазақ", "сабақ"], "он", "оң"),  # Kazakh context
        ([], "так", "так"),
        (["айдос", "келді"], "Калай", "Калай"),  # capital mid-sentence: probably a name
        ([], "крч", "крч"),  # slang is suggested, not replaced
        ([], "барам", "барам"),  # colloquial form kept
        ([], "kaspi", "kaspi"),
        ([], "қалай", "қалай"),
    ],
)
def test_correct(ac: Autocorrect, left: list[str], word: str, expected: str) -> None:
    assert ac.correct(word, left) == expected


def test_suggest(ac: Autocorrect) -> None:
    assert ac.suggest("крч", []) == ["короче"]
    assert ac.suggest("кринж", []) == []  # synonym, not an abbreviation: leave alone
    assert "оң" in ac.suggest("он", ["привет"])
    assert ac.suggest("Калай", [])[0] == "Қалай"


def test_without_context_it_does_not_guess_language(ac: Autocorrect) -> None:
    flat = Autocorrect(ac.lexicon, use_context=False)
    assert flat.kazakh_prior(["бүгін", "қазақ"]) == 0.5


@pytest.mark.parametrize(
    ("short", "full", "expected"),
    [
        ("крч", "короче", True),
        ("пж", "пожалуйста", True),
        ("блмим", "білмеймін", True),
        ("бзр", "базар жоқ", True),
        ("кринж", "стыдно", False),
        ("краш", "красивый", False),
        ("го", "пошли", False),
        ("ок", "ок", False),
    ],
)
def test_is_abbreviation(short: str, full: str, expected: bool) -> None:
    assert is_abbreviation(short, full) is expected


def test_lexicon_round_trip(tmp_path, ac: Autocorrect) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "lex.json"
    ac.lexicon.save(path)
    again = Lexicon.load(path)
    assert again.kk == ac.lexicon.kk and again.ru == ac.lexicon.ru


def test_build_takes_only_kazakh_lettered_chat_words() -> None:
    lex = Lexicon.build(
        ["Қалай жақсы", "қалай"], ["калай барам ғой", "ғой", "калай"], ru_freq={"как": 1e-3}
    )
    assert lex.kk["қалай"] == 2
    assert lex.kk["ғой"] == 2  # from chat, has a Kazakh letter, seen twice
    assert "калай" not in lex.kk and "барам" not in lex.kk


def test_partial_restoration(ac: Autocorrect) -> None:
    lex = Lexicon(kk=Counter({"әдемі": 50, "сұрақ": 40, "және": 100000}), ru={})
    a = Autocorrect(lex)
    assert a.correct("адемі", []) == "әдемі"  # і typed, ә missing
    assert a.correct("сурақ", []) == "сұрақ"
    assert a.correct("әдемі", []) == "әдемі"


def test_spelling() -> None:
    lex = Lexicon(
        kk=Counter({"керек": 500, "жақсы": 400, "және": 100000}),
        ru={"привет": 1e-4, "просто": 1e-3},
        chat=Counter({"калай": 50}),
    )
    a = Autocorrect(lex)
    assert a.correct("керк", []) == "керек"  # dropped vowel
    assert a.correct("простт", []) == "просто"  # neighbouring key
    assert a.correct("калй", []) == "калай"  # chat form, style kept
    assert a.correct("калай", ["қалай"]) == "калай"  # known chat word, no restoration data
    assert "керек" in a.suggest("ккрек", [])


def test_closest_suggestion_fixes_a_one_edit_typo(ac: Autocorrect) -> None:
    bold = copy.copy(ac)
    bold.fix_edits = 1
    assert ac.correct("керез", []) == "керез"  # too far for the strict typo rule
    assert bold.correct("керез", []) == "керек"
    assert bold.correct("Керез", []) == "Керек"
    assert bold.correct("кирэз", []) == "кирэз"  # two edits: only suggested
    assert bold.correct("крч", []) == "крч"  # slang stays
