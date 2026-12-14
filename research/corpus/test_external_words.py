from external_words import held_out_counts, read_counts


def test_counts_join_letter_cases_and_skip_other_tokens() -> None:
    lines = ["1\tҚала\t3\n", "2\tқала\t4\n", "3\t,\t100\n", "4\tabc\t5\n", "broken\n"]
    assert read_counts(lines) == {"қала": 7}


def test_held_out_sentences_are_counted_for_removal() -> None:
    lines = ["1\tҚала үлкен.\n", "2\tбасқа сөйлем\n"]
    assert held_out_counts(lines, {"қала үлкен"}) == {"қала": 1, "үлкен": 1}
