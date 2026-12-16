from merge import add_comments

from qazaq_nlp.data import Message


def message(text: str, source: str = "youtube") -> Message:
    return Message(source, "c", 1, "u", "2026-01-01T00:00:00Z", text)


def test_only_new_comments_are_added() -> None:
    train = [message("бұл чатта болған ұзақ сөз", "telegram")]
    comments = [
        message("бұл чатта болған ұзақ сөз"),
        message("жаңа пікір"),
        message("жаңа пікір"),
        message("тестте тұрған ұзақ пікір осы"),
    ]
    merged = add_comments(train, comments, {"тестте тұрған ұзақ пікір осы"})
    assert [m.text for m in merged] == ["бұл чатта болған ұзақ сөз", "жаңа пікір"]
