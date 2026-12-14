from convert_labels import convert, strip_punctuation


def row(number: str, typed: str, correct: str, slang: str = "") -> dict[str, str]:
    return {"id": number, "typed": typed, "correct": correct, "is_slang": slang, "context": typed}


def test_punctuation_is_removed_only_at_the_ends() -> None:
    assert strip_punctuation(" қалай?! ") == "қалай"
    assert strip_punctuation("что-то") == "что-то"


def test_bad_rows_are_dropped_and_named() -> None:
    original = {"1": "калай", "2": "крч", "3": "кринж", "4": "ок", "5": "бар"}
    rows = [
        row("1", "калай", "қалай."),
        row("2", "крч", "короче", "1"),
        row("3", "кринж", "кринж", "1"),
        row("4", "ок", ""),
        row("5", "бар", "бар", "1(0)"),
        row("9", "бар", "бар"),
    ]
    good, problems = convert(rows, original)
    assert [(r["correct"], r["is_slang"]) for r in good] == [
        ("қалай", "0"),
        ("короче", "1"),
        ("кринж", "0"),
    ]
    assert problems == {
        "correct is empty": ["4"],
        "is_slang is not 0, 1 or empty": ["5"],
        "unknown id": ["9"],
    }
