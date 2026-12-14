import pytest
from anonymize import anonymize, hash_id, load_salt
from youtube import comments, rows, save, video_id

from qazaq_nlp.data import load_corpus

SALT = b"test-salt"


def test_anonymize_hides_contacts_and_keeps_the_text() -> None:
    text = "@aru.k  жазш mail@test.kz, +7 (701) 123-45-67 https://example.com/x бағасы 15000 тг"
    assert anonymize(text) == "<USER> жазш <EMAIL>, <PHONE> <URL> бағасы 15000 тг"
    assert anonymize("Дана кайдасн", {"дана"}) == "<NAME> кайдасн"


def test_ids_are_keyed_and_the_salt_is_kept(tmp_path) -> None:
    assert hash_id("abc", SALT) == hash_id("abc", SALT) != hash_id("abc", b"other")
    assert len(hash_id("abc", SALT)) == 10
    assert load_salt(tmp_path / "salt") == load_salt(tmp_path / "salt")


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=abcdefghijk&t=5",
        "https://youtu.be/abcdefghijk?si=x",
        "https://youtube.com/shorts/abcdefghijk",
        "abcdefghijk",
    ],
)
def test_video_id(url: str) -> None:
    assert video_id(url) == "abcdefghijk"


def test_video_id_rejects_other_links() -> None:
    with pytest.raises(ValueError):
        video_id("https://example.com/page")


def snippet(text: str) -> dict:
    return {
        "textDisplay": text,
        "publishedAt": "2026-01-02T03:04:05Z",
        "authorChannelId": {"value": "channel"},
    }


def fake_get(resource: str, params: dict[str, str]) -> dict:
    """Two pages of threads; the first thread has more replies than it carries."""
    if resource == "comments":
        return {"items": [{"id": f"r{i}", "snippet": snippet(f"жауап {i}")} for i in range(2)]}
    first = "pageToken" not in params
    thread = {
        "snippet": {
            "topLevelComment": {"id": "a" if first else "b", "snippet": snippet("кино кушт")},
            "totalReplyCount": 2 if first else 0,
        }
    }
    return {"items": [thread], **({"nextPageToken": "2"} if first else {})}


def test_comments_follow_pages_and_replies() -> None:
    assert [c["id"] for c in comments("video", fake_get)] == ["a", "r0", "r1", "b"]


def test_rows_drop_repeats_and_non_cyrillic_and_load_as_a_corpus(tmp_path) -> None:
    found = [{"id": str(i), **snippet(t)} for i, t in enumerate(["Сәлем", "сәлем", "nice", "@x"])]
    made = rows("video", found, SALT)
    assert [r["text"] for r in made] == ["Сәлем"]
    assert made[0]["user_id"] == hash_id("channel", SALT)

    path = tmp_path / "youtube.csv"
    assert save(path, made) == 1
    assert save(path, made) == 1  # the same video again replaces its rows
    assert save(path, rows("other", found, SALT)) == 2
    assert [m.source for m in load_corpus(path)] == ["youtube", "youtube"]
