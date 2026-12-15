from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.backoff import Backoff
from qazaq_nlp.lexicon import Lexicon

FORMS = {"қазақстан": 500, "ақпарат": 90, "бала": 80, "бағдарлама": 70, "сөз": 5, "соз": 4}


def test_restores_from_the_big_list_and_keeps_what_it_has() -> None:
    backoff = Backoff(FORMS)
    assert backoff.restore("казакстан") == "қазақстан"
    assert backoff.restore("бала") is None
    assert backoff.restore("соз") is None  # both spellings are words of similar frequency
    assert backoff.restore("неизвестное") is None


def test_autocorrect_asks_it_only_about_unknown_words() -> None:
    lexicon = Lexicon.build(["қалай"] * 5, ru_freq={"акпарат": 0.001})
    plain = Autocorrect(lexicon)
    backed = Autocorrect(lexicon, backoff=Backoff(FORMS))
    assert plain.correct("казакстан", []) == "казакстан"
    assert backed.correct("казакстан", []) == "қазақстан"
    assert backed.correct("акпарат", []) == "акпарат"  # our own lists know it
    assert "қазақстан" in backed.suggest("казакстан", [])


def test_a_word_of_the_big_list_is_not_treated_as_a_typo() -> None:
    lexicon = Lexicon.build(["ақпарам"] * 5)
    assert Autocorrect(lexicon, backoff=Backoff(FORMS)).correct("ақпарат", []) == "ақпарат"
