"""Collect the comments of YouTube videos through the official YouTube Data API.

Usage (from the repo root, with YOUTUBE_API_KEY in research/collect/.env):
    uv run --project packages/qazaq_nlp --env-file research/collect/.env \
        python research/collect/youtube.py URL [URL ...]
    ... python research/collect/youtube.py --file data/collected/videos.txt

Writes data/collected/youtube.csv (never in git) with the columns of corpus.csv. Names of
authors and channels are not stored: ids are keyed hashes, and the text is anonymized before
it reaches the disk. Running a video again replaces its rows. Prints counts, never text.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from anonymize import anonymize, hash_id, load_salt, name_pattern

API = "https://www.googleapis.com/youtube/v3/"
FIELDS = ("source", "chat_id", "message_id", "user_id", "date", "text")
_VIDEO_ID = re.compile(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([\w-]{11})(?![\w-])")
MAX_WORDS = 40  # longer texts are pasted announcements, not chat
COPIED_WORDS = 8  # the same text this long from another author is copy-paste
_CYRILLIC = re.compile(r"[а-яёәғқңөұүһі]", re.IGNORECASE)

Get = Callable[[str, dict[str, str]], dict]
# Refusals that Google's side recovers from, unlike a disabled or unknown video.
TEMPORARY = {"processingFailure", "backendError", "internalError", "networkError"}


class ApiError(Exception):
    """The API refused a request. The message is its reason code, such as commentsDisabled."""


def video_id(url: str) -> str:
    if match := _VIDEO_ID.search(url):
        return match[1]
    if re.fullmatch(r"[\w-]{11}", url):
        return url
    raise ValueError(f"not a YouTube video link: {url}")


def api_get(key: str) -> Get:
    def get(resource: str, params: dict[str, str]) -> dict:
        url = f"{API}{resource}?{urllib.parse.urlencode(params)}"
        # The key goes in a header so that it cannot show up in an error with the address.
        request = urllib.request.Request(url, headers={"X-Goog-Api-Key": key})  # noqa: S310
        try:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed host
                return json.load(response)
        except urllib.error.HTTPError as error:
            raise ApiError(_reason(error)) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            raise ApiError("networkError") from None

    return get


def _reason(error: urllib.error.HTTPError) -> str:
    try:
        return json.load(error)["error"]["errors"][0]["reason"]
    except (ValueError, KeyError, IndexError):
        return f"HTTP {error.code}"


def comments(video: str, get: Get) -> Iterator[dict]:
    """Every comment and reply of a video, each as the API's snippet plus its id."""
    params = {"part": "snippet,replies", "videoId": video}
    for thread in _pages("commentThreads", params, get):
        top = thread["snippet"]["topLevelComment"]
        yield {"id": top["id"], **top["snippet"]}
        replies = thread.get("replies", {}).get("comments", [])
        # A thread carries only a few replies; the rest need their own requests.
        if thread["snippet"]["totalReplyCount"] > len(replies):
            replies = _pages("comments", {"part": "snippet", "parentId": top["id"]}, get)
        for reply in replies:
            yield {"id": reply["id"], **reply["snippet"]}


def retrying(get: Get, attempts: int = 4, wait: float = 2.0) -> Get:
    def repeat(resource: str, params: dict[str, str]) -> dict:
        for attempt in range(attempts - 1):
            try:
                return get(resource, params)
            except ApiError as error:
                if str(error) not in TEMPORARY:
                    raise
                time.sleep(wait * 2**attempt)
        return get(resource, params)

    return repeat


def take(found: Iterator[dict], limit: int) -> tuple[list[dict], str]:
    """Up to `limit` comments. A failure half way keeps what came before and names the reason."""
    taken: list[dict] = []
    try:
        for comment in found:
            taken.append(comment)
            if len(taken) >= limit:
                break
    except ApiError as error:
        return taken, str(error)
    return taken, ""


def _pages(resource: str, params: dict[str, str], get: Get) -> Iterator[dict]:
    query = {**params, "maxResults": "100", "textFormat": "plainText"}
    while True:
        page = get(resource, query)
        yield from page.get("items", [])
        if not (token := page.get("nextPageToken")):
            return
        query = {**query, "pageToken": token}


def rows(
    video: str, found: Iterable[dict], salt: bytes, names: re.Pattern[str] | None = None
) -> list[dict[str, str]]:
    """Corpus rows of one video, oldest first, cleaned like the rest of the corpus."""
    seen: set[tuple[str, str]] = set()
    copied: set[str] = set()
    out = []
    for comment in sorted(found, key=lambda c: c["publishedAt"]):
        text = anonymize(comment["textDisplay"], names)
        # Placeholders are Latin, so a comment that was only a mention or a link drops out.
        length = len(text.split())
        author = comment.get("authorChannelId", {}).get("value", "")
        if not _CYRILLIC.search(text) or length > MAX_WORDS:
            continue
        if (author, text) in seen or (length >= COPIED_WORDS and text in copied):
            continue
        seen.add((author, text))
        copied.add(text)
        out.append(
            {
                "source": "youtube",
                "chat_id": hash_id(video, salt),
                "message_id": str(len(out) + 1),
                "user_id": hash_id(author, salt) if author else "",
                "date": comment["publishedAt"],
                "text": text,
            }
        )
    return out


def save(path: Path, new: list[dict[str, str]]) -> int:
    """Merge into the file, replacing the videos that were fetched again. Returns the total."""
    old = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            old = list(csv.DictReader(f))
    replaced = {row["chat_id"] for row in new}
    merged = [row for row in old if row["chat_id"] not in replaced] + new
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(merged)
    return len(merged)


def collected(path: Path) -> set[str]:
    """Hashed ids of the videos already in the file."""
    if not path.exists():
        return set()
    with path.open(encoding="utf-8", newline="") as f:
        return {row["chat_id"] for row in csv.DictReader(f)}


def read_lines(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("urls", nargs="*", help="video links or ids")
    ap.add_argument("--file", type=Path, help="text file with one link per line")
    ap.add_argument("--out", type=Path, default=Path("data/collected/youtube.csv"))
    ap.add_argument("--names", type=Path, default=Path("data/collected/names.txt"))
    ap.add_argument("--max", type=int, default=20_000, help="comments per video")
    ap.add_argument("--skip-collected", action="store_true", help="only videos not in the file")
    args = ap.parse_args()

    urls = args.urls + (read_lines(args.file) if args.file else [])
    if not urls:
        ap.error("give video links or --file")
    if not (key := os.environ.get("YOUTUBE_API_KEY")):
        ap.error("YOUTUBE_API_KEY is not set, see research/collect/README.md")
    names = name_pattern(read_lines(args.names)) if args.names.exists() else None
    salt = load_salt(args.out.parent / "salt")
    get = retrying(api_get(key))
    done = collected(args.out) if args.skip_collected else set()

    for number, url in enumerate(urls, 1):
        try:
            video = video_id(url)
        except ValueError as error:
            print(f"video {number}: skipped, {error}", flush=True)
            continue
        if hash_id(video, salt) in done:
            continue
        fetched, failure = take(comments(video, get), args.max)
        found = rows(video, fetched, salt, names)
        report = f"video {number}: {len(fetched)} fetched, {len(found)} kept"
        if found:
            report += f", file has {save(args.out, found)}"
        print(report + (f", stopped by {failure}" if failure else ""), flush=True)
        if failure in {"quotaExceeded", "keyInvalid", "API_KEY_INVALID"}:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
