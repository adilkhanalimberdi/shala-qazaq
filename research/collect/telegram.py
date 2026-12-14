"""Rebuild the Telegram messages from the raw exports without the per-chat cap, for train only.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python research/collect/telegram.py \
        --raw data/drive/shalaQazaq/data/raw

The cleaning repeats the team's parsing notebook. It first checks that with the cap of 3 500 it
gives the Telegram part of corpus.csv back. Then it writes data/splits/train_full.csv: train.csv
with every message of the chats that are already in train. Dev and test chats are not touched.
Prints counts, never text. Both files stay local.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path

from qazaq_nlp.data import Message, drop_test_contexts, load_corpus, load_typos
from qazaq_nlp.tokenize import words

CAP = 3500
MAX_WORDS = 40
COPIED_WORDS = 8
_MEDIA = re.compile(r"\[(photo|video|voice|audio|sticker|file|gif)\]")
_LETTER = re.compile(r"[^\W\d_]")
_PLACEHOLDER = re.compile(r"<\w+>")


def glue_text(text: str | list) -> str:
    """Telegram stores text as a string or a list of pieces. Mentioned people are hidden."""
    if isinstance(text, str):
        return text
    parts = []
    for piece in text:
        if isinstance(piece, str):
            parts.append(piece)
        elif piece["type"] in ("mention", "mention_name"):
            parts.append("<USER>")
        else:
            parts.append(piece["text"])
    return "".join(parts)


def message_date(message: dict) -> str:
    if "date_unixtime" in message:
        moment = datetime.fromtimestamp(int(message["date_unixtime"]), UTC)
    else:
        moment = datetime.fromisoformat(message["date"])
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def participant_names(chats: Iterable[dict]) -> set[str]:
    return {
        word
        for data in chats
        for message in data["messages"]
        for word in re.findall(r"\w+", message.get("from") or "")
        if len(word) >= 3 and word[0].isupper() and word[1:].islower()
    }


def clean(text: str, names: Sequence[re.Pattern[str]]) -> str:
    text = re.sub(r"https?://\S+|www\.\S+|t\.me/\S+", " <URL> ", text)
    text = re.sub(r"\S+@\S+\.\S+", " <EMAIL> ", text)
    text = re.sub(r"\+?\d[\d\s\-()]{8,}\d", " <PHONE> ", text)
    text = re.sub(r"@\w+", " <USER> ", text)
    for name in names:
        text = name.sub(" <NAME> ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_noise(message: dict) -> bool:
    author = message.get("from") or ""
    return (
        message.get("type", "message") != "message"
        or "via_bot" in message
        or " via @" in author
        or bool(re.search(r"bot$", author, re.IGNORECASE))
        or "forwarded_from" in message
        or bool(message.get("forwarded"))
    )


def parse(chats: Sequence[dict], names: Iterable[str]) -> list[dict[str, str]]:
    """Cleaned messages of the exports, oldest first. `chats`: parsed result.json files."""
    patterns = [re.compile(rf"\b{name}\w*", re.IGNORECASE) for name in sorted(names)]
    ids: set[tuple[str, str]] = set()
    sent: set[tuple[str, str, str, str]] = set()
    copied: set[str] = set()
    out = []
    for data in chats:
        chat = str(data.get("chat", data)["id"])
        for message in data["messages"]:
            raw = glue_text(message.get("text", ""))
            number = (chat, str(message.get("id", "")))
            if number in ids:
                continue
            ids.add(number)
            if _is_noise(message):
                continue
            author, date = str(message.get("from_id", "")), message_date(message)
            key = (chat, author, date, raw)  # the same text sent twice in one second
            raw = _MEDIA.sub("", raw).strip()
            if key in sent or not _LETTER.search(raw) or len(raw.split()) > MAX_WORDS:
                continue
            sent.add(key)
            text = clean(raw, patterns)
            if not _PLACEHOLDER.sub("", text).strip():
                continue
            if len(text.split()) >= COPIED_WORDS:
                if text in copied:
                    continue
                copied.add(text)
            out.append({"chat": chat, "author": author, "date": date, "text": text})
    return sorted(out, key=lambda row: row["date"])


def newest(rows: Sequence[dict[str, str]], cap: int) -> list[dict[str, str]]:
    by_chat: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_chat[row["chat"]].append(row)
    return [row for part in by_chat.values() for row in part[-cap:]]


def corpus_chats(rows: Sequence[dict[str, str]], corpus: Sequence[Message]) -> dict[str, str]:
    """Raw chat id -> the corpus chat_id, found by the send times."""
    at: dict[str, set[str]] = defaultdict(set)
    for message in corpus:
        if message.source == "telegram":
            at[message.date].add(message.chat_id)
    votes: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        votes[row["chat"]].update(at.get(row["date"], ()))
    return {chat: found.most_common(1)[0][0] for chat, found in votes.items() if found}


def long_texts(messages: Iterable[Message], min_words: int = 4) -> set[str]:
    return {m.text.lower() for m in messages if len(m.text.split()) >= min_words}


def report(name: str, messages: Sequence[Message]) -> None:
    texts = [m.text.lower() for m in messages]
    counts = Counter(texts)
    total = sum(len(words(t)) for t in texts)
    once = sum(len(words(t)) for t in counts)
    top = sum(c for _, c in counts.most_common(20))
    print(
        f"{name}: {len(texts)} messages, {len(counts)} different texts, {total} words "
        f"({once} if every text is counted once), {len({w for t in counts for w in words(t)})} "
        f"different words, 20 most frequent texts are {top / len(texts):.1%} of messages"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=Path("data/processed"))
    ap.add_argument("--splits", type=Path, default=Path("data/splits"))
    args = ap.parse_args()

    paths = sorted(args.raw.glob("telegram/**/*.json"))
    chats = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    extra = (args.raw / "extra_names.txt").read_text(encoding="utf-8").splitlines()
    names = participant_names(chats) | {line.strip() for line in extra if line.strip()}
    parsed = parse(chats, names)
    corpus = load_corpus(args.data / "corpus.csv")
    mapping = corpus_chats(parsed, corpus)

    theirs = Counter((m.date, m.text) for m in corpus if m.source == "telegram")
    ours = Counter((r["date"], r["text"]) for r in newest(parsed, CAP))
    same = sum((theirs & ours).values())
    print(
        f"check: corpus has {theirs.total()} Telegram messages, rebuilt {ours.total()}, "
        f"identical {same} ({same / theirs.total():.1%})"
    )

    splits = {s: load_corpus(args.splits / f"{s}.csv") for s in ("train", "dev", "test")}
    train_chats = {m.chat_id for m in splits["train"] if m.source == "telegram"}
    full = [
        Message("telegram", mapping[r["chat"]], number, "", r["date"], r["text"])
        for number, r in enumerate(parsed, 1)
        if mapping.get(r["chat"]) in train_chats
    ]
    held_out = long_texts(splits["dev"] + splits["test"])
    before = len(full)
    full = [m for m in full if m.text.lower() not in held_out]
    print(f"removed as also being in dev or test: {before - len(full)}")
    full = drop_test_contexts(full, load_typos(args.data / "typos.csv"))
    merged = [m for m in splits["train"] if m.source != "telegram"] + full

    report("train now", splits["train"])
    report("train full", merged)
    for chat in sorted(train_chats):
        part = [m for m in merged if m.chat_id == chat]
        different = len({m.text.lower() for m in part})
        print(f"  chat {chat[:4]}: {len(part)} messages, {different} different")

    path = args.splits / "train_full.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "chat_id", "message_id", "user_id", "date", "text"])
        for m in merged:
            writer.writerow([m.source, m.chat_id, m.message_id, m.user_id, m.date, m.text])
    print(f"written {path}")


if __name__ == "__main__":
    main()
