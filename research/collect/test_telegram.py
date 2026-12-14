from telegram import corpus_chats, glue_text, newest, parse

from qazaq_nlp.data import Message


def message(number: int, text: str, **extra) -> dict:
    return {
        "id": number,
        "from": "Айгерім",
        "from_id": "u1",
        "date_unixtime": str(number),
        **extra,
    } | {"text": text}


def test_glue_text_hides_mentions() -> None:
    pieces = ["сол ", {"type": "mention_name", "text": "Дана"}, " айтты"]
    assert glue_text(pieces) == "сол <USER> айтты"


def test_parse_repeats_the_notebook_rules() -> None:
    long_text = "бұл өте ұзақ хабарлама бәріне бірдей жіберілген сөз"
    chat = {
        "id": 7,
        "messages": [
            message(1, "данаға айт"),
            message(1, "данаға айт"),  # the same message from a second export file
            message(2, "ок"),
            message(3, "ок"),  # said again later: real, not a repeat
            message(4, long_text),
            message(5, long_text),
            message(6, "😂"),
            message(7, "жарнама", forwarded_from="channel"),
            message(8, "https://example.com"),
        ],
    }
    rows = parse([chat], ["Дана"])
    assert [r["text"] for r in rows] == ["<NAME> айт", "ок", "ок", long_text]


def test_newest_keeps_the_last_of_each_chat() -> None:
    rows = [{"chat": "a", "text": str(i)} for i in range(5)]
    assert [r["text"] for r in newest(rows, 2)] == ["3", "4"]


def test_chats_are_matched_by_send_time() -> None:
    corpus = [Message("telegram", "hash", 1, "u", "2026-01-01T00:00:00Z", "ок")]
    assert corpus_chats([{"chat": "7", "date": "2026-01-01T00:00:00Z"}], corpus) == {"7": "hash"}
