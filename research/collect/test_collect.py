import pytest
from anonymize import anonymize, hash_id, load_salt, name_pattern
from youtube import (
    ApiError,
    api_get,
    collected,
    comments,
    retrying,
    rows,
    save,
    take,
    video_id,
)

from qazaq_nlp.data import load_corpus

SALT = b"test-salt"


def test_anonymize_hides_contacts_and_keeps_the_text() -> None:
    text = "@aru.k  жазш mail@test.kz, +7 (701) 123-45-67 https://example.com/x бағасы 15000 тг"
    assert anonymize(text) == "<USER> жазш <EMAIL>, <PHONE> <URL> бағасы 15000 тг"
    names = name_pattern(["Дана"])
    assert anonymize("данаға айт, кайдасн Дана", names) == "<NAME> айт, кайдасн <NAME>"
    assert anonymize("мында ма", names) == "мында ма"
    assert name_pattern([]) is None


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


def flaky(failures: int, reason: str = "processingFailure"):
    calls = []

    def get(resource: str, params: dict[str, str]) -> dict:
        calls.append(resource)
        if len(calls) <= failures:
            raise ApiError(reason)
        return {"items": []}

    return get


def test_temporary_failures_are_retried_and_others_are_not() -> None:
    assert retrying(flaky(2), wait=0)("comments", {}) == {"items": []}
    with pytest.raises(ApiError):
        retrying(flaky(9), wait=0)("comments", {})
    with pytest.raises(ApiError):
        retrying(flaky(1, "commentsDisabled"), wait=0)("comments", {})


def test_network_errors_become_retryable(monkeypatch) -> None:
    def timeout(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr("urllib.request.urlopen", timeout)
    with pytest.raises(ApiError, match="networkError"):
        api_get("key")("comments", {})


def test_a_failure_half_way_keeps_what_was_fetched() -> None:
    def broken():
        yield {"id": "1"}
        raise ApiError("processingFailure")

    assert take(broken(), 10) == ([{"id": "1"}], "processingFailure")
    assert take(iter([{"id": "1"}, {"id": "2"}]), 1) == ([{"id": "1"}], "")


def test_rows_follow_the_corpus_cleaning_rules() -> None:
    long_text = "бұл " * 41
    copied = "мына сілтемеге кіріп тегін сыйлық алып кетіңдер бәрің"
    found = [
        {"id": "1", **snippet("ок")},
        {"id": "2", **snippet("ок")},
        {"id": "3", **snippet("ок"), "authorChannelId": {"value": "other"}},
        {"id": "4", **snippet(long_text)},
        {"id": "5", **snippet(copied)},
        {"id": "6", **snippet(copied), "authorChannelId": {"value": "other"}},
    ]
    made = rows("video", found, SALT)
    assert [r["text"] for r in made] == ["ок", "ок", copied]
    assert [r["message_id"] for r in made] == ["1", "2", "3"]


def test_rows_drop_non_cyrillic_and_load_as_a_corpus(tmp_path) -> None:
    found = [{"id": str(i), **snippet(t)} for i, t in enumerate(["Сәлем", "Сәлем", "nice", "@x"])]
    made = rows("video", found, SALT)
    assert [r["text"] for r in made] == ["Сәлем"]
    assert made[0]["user_id"] == hash_id("channel", SALT)

    path = tmp_path / "youtube.csv"
    assert save(path, made) == 1
    assert save(path, made) == 1  # the same video again replaces its rows
    assert save(path, rows("other", found, SALT)) == 2
    assert collected(path) == {hash_id("video", SALT), hash_id("other", SALT)}
    assert collected(tmp_path / "missing.csv") == set()
    assert [m.source for m in load_corpus(path)] == ["youtube", "youtube"]
