import pytest

from survey_api.antispam import TextRuleError, analyze, check_rules, clean_text, words

HONEST = (
    "сәлем крч ертең универге барамын ба білмеймін, автобус өте баяу жүреді сондықтан кешігемін"
)


def run(text: str, **kw: object):
    params: dict[str, object] = {
        "kind": "explain",
        "prompt_texts": ("Досыңа үйіңе қалай жетуге болатынын түсіндір.",),
        "target": None,
        "ms_elapsed": 60_000,
        "keystrokes": len(text),
        "pasted": False,
        "honeypot": False,
    }
    params.update(kw)
    return analyze(text, **params)  # type: ignore[arg-type]


def test_honest_mixed_text_is_ok() -> None:
    verdict = run(HONEST)
    assert verdict.status == "ok", verdict.flags


def test_clean_text_keeps_spelling_and_drops_control_chars() -> None:
    assert clean_text("  калай​ крч\r\n\n\n\nок\x00 ") == "калай крч\n\nок"


def test_words_handles_kazakh_letters_and_hyphens() -> None:
    assert words("Қалай-сың? 123 ок") == ["қалай-сың", "ок"]


@pytest.mark.parametrize(
    ("text", "kind", "code"),
    [
        ("", "explain", "too_short"),
        ("а" * 801, "explain", "too_long"),
        ("а" * 301, "rewrite", "too_long"),
    ],
)
def test_rules(text: str, kind: str, code: str) -> None:
    with pytest.raises(TextRuleError) as err:
        check_rules(text, kind)
    assert err.value.code == code


@pytest.mark.parametrize(
    ("text", "kw", "flag"),
    [
        (HONEST, {"pasted": True}, "pasted"),
        (HONEST, {"honeypot": True}, "honeypot"),
        (HONEST, {"ms_elapsed": 1500}, "too_fast"),
        ("лол лол лол лол лол лол лол лол лол лол лол", {}, "low_diversity"),
        ("йцукенгшщз фывапролдж йцукенгшщз фывапролдж ячсмить", {}, "keyboard_mash"),
        ("1234 5678 !!!! ???? 9999 0000 1111 2222 3333 4444 сәлем", {}, "few_letters"),
        ("Досыңа үйіңе қалай жетуге болатынын түсіндір.", {}, "copied_prompt"),
    ],
)
def test_suspect_flags(text: str, kw: dict[str, object], flag: str) -> None:
    verdict = run(text, **kw)
    assert flag in verdict.flags
    assert verdict.status == "suspect"


def test_latin_and_same_as_target_are_info_only() -> None:
    latin = run("salem krch erten univerge baramyn ba bilmeimin avtobus ote bayau zhuredi")
    assert "latin_script" in latin.flags and latin.status == "ok"
    same = run(
        "Қалайсың? Ертең сабаққа барасың ба?",
        kind="rewrite",
        target="Қалайсың? Ертең сабаққа барасың ба?",
    )
    assert "same_as_target" in same.flags and same.status == "ok"


@pytest.mark.parametrize("text", ["ок", ".", "все се", "бір екі үш"])
def test_short_texts_are_allowed(text: str) -> None:
    check_rules(text, "explain")
    check_rules(text, "rewrite")


def test_stretched_letters_are_info_only() -> None:
    verdict = run("туган кунымееееееен бакытты бол бай бол бәрі жақсы болсын досым")
    assert "repeated_chars" in verdict.flags
    assert verdict.status == "ok"


def test_repeated_letters_pass_rules_but_are_flagged() -> None:
    junk = "а а а а а а а а а а"
    check_rules(junk, "explain")  # accepted, cleaned up later
    assert "low_diversity" in run(junk).flags
    assert run(junk).status == "suspect"
