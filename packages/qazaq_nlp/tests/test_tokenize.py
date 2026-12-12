from qazaq_nlp import Kind, tokenize, words


def kinds(text: str) -> list[tuple[str, Kind]]:
    return [(t.text, t.kind) for t in tokenize(text) if t.kind is not Kind.SPACE]


def test_round_trip() -> None:
    text = "Сәлем @aidos! крч ертең 10:30-да кездесеміз, https://sdu.edu.kz қара 🙂\nпж"
    assert "".join(t.text for t in tokenize(text)) == text


def test_offsets() -> None:
    text = "мен калай"
    tok = [t for t in tokenize(text) if t.kind is Kind.WORD][1]
    assert text[tok.start : tok.end] == "калай"


def test_kinds() -> None:
    got = kinds("<NAME> айтты: @user #тег kaspi.kz 5000 тг, кто-то кетті😂")
    assert ("<NAME>", Kind.PLACEHOLDER) in got
    assert ("@user", Kind.MENTION) in got
    assert ("#тег", Kind.HASHTAG) in got
    assert ("kaspi.kz", Kind.URL) in got
    assert ("5000", Kind.NUMBER) in got
    assert ("кто-то", Kind.WORD) in got
    assert ("😂", Kind.OTHER) in got


def test_words() -> None:
    assert words("ертең 10-да барам ба?") == ["ертең", "да", "барам", "ба"]
