from qazaq_nlp.morphology import SuffixRestorer, harmonious

FORMS = {
    "қала": 10,
    "қалаға": 5,
    "бала": 10,
    "балаға": 5,
    "дала": 10,
    "далаға": 5,
    "мектеп": 10,
    "мектепке": 5,
    "көше": 10,
    "жаңалық": 10,
}


def restorer() -> SuffixRestorer:
    return SuffixRestorer(FORMS, min_stems_per_ending=2)


def test_restores_a_form_that_is_in_no_list() -> None:
    assert restorer().restore("жаналыкка") is None  # no ending "қа" was learned
    assert restorer().restore("жаналыкга") == "жаңалықға"  # learned ending "ға" on a known stem


def test_keeps_typed_kazakh_letters_and_short_words() -> None:
    assert restorer().restore("жаңалыкга") == "жаңалықға"
    assert restorer().restore("кала") is None
    assert restorer().restore("қонаққа") is None


def test_vowel_harmony_rejects_mixed_joins() -> None:
    assert harmonious("қала", "ға")
    assert not harmonious("көше", "ға")
    assert restorer().restore("кошега") is None
