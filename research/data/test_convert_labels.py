from convert_labels import convert, read_originals, strip_punctuation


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


def test_originals_of_both_sheets_are_read_and_a_missing_one_is_skipped(tmp_path) -> None:
    first, second = tmp_path / "a.csv", tmp_path / "b.csv"
    first.write_text("id,typed\n1,калай\n", "utf-8")
    second.write_text("id,typed\n551,крч\n", "utf-8")
    paths = [first, second, tmp_path / "none.csv"]
    assert read_originals(paths) == {"1": "калай", "551": "крч"}
