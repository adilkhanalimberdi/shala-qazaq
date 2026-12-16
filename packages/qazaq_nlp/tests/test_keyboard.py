import json

from qazaq_nlp.keyboard import build_autocorrect, read_public_counts


def test_built_keyboard_uses_the_public_counts_as_a_back_off() -> None:
    keyboard = build_autocorrect(["қалай"] * 5, [], {}, {}, {"қазақстан": 9, "сирек": 1})
    assert keyboard.correct("калай", []) == "қалай"
    assert keyboard.correct("казакстан", []) == "қазақстан"
    assert not keyboard.backoff.knows("сирек")


def test_public_counts_are_optional(tmp_path) -> None:
    assert read_public_counts(tmp_path) == {}
    (tmp_path / "external").mkdir()
    (tmp_path / "external" / "kk_words.json").write_text(json.dumps({"сөз": 7}), "utf-8")
    assert read_public_counts(tmp_path) == {"сөз": 7}


def test_reference_can_be_read_gzipped(tmp_path) -> None:
    import gzip

    from qazaq_nlp.keyboard import read_reference

    with gzip.open(tmp_path / "kk_reference.txt.gz", "wt", encoding="utf-8") as f:
        f.write("бір\nекі\n")
    assert read_reference(tmp_path) == ["бір", "екі"]
