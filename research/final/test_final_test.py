from final_test import MIN_MISSPELLED, check_ready


def test_it_runs_only_with_enough_words_and_only_once(tmp_path) -> None:
    out = tmp_path / "results.json"
    assert check_ready(MIN_MISSPELLED, out, allow_small=False) is None
    assert "only 76" in check_ready(76, out, allow_small=False)
    assert check_ready(76, out, allow_small=True) is None
    out.write_text("{}", "utf-8")
    assert "used once" in check_ready(MIN_MISSPELLED, out, allow_small=True)
