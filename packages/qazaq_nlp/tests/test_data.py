from pathlib import Path

import pytest

from qazaq_nlp.data import (
    Message,
    TypoPair,
    assign_splits,
    drop_test_contexts,
    load_corpus,
    load_slang,
    load_typos,
    split_messages,
)


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_load_files(tmp_path: Path) -> None:
    corpus = write(
        tmp_path / "corpus.csv",
        "source,chat_id,message_id,user_id,date,text\n"
        'telegram,c1,1,u1,2026-01-01T00:00:00Z,"калай, жагдай"\n',
    )
    typos = write(
        tmp_path / "typos.csv", "typed,correct,is_slang,context\nпж,пожалуйста,1,пж кел\n"
    )
    slang = write(tmp_path / "slang.csv", "short,full,lang\nКрч,короче,ru\nой,ой,kk\n")

    [m] = load_corpus(corpus)
    assert m.text == "калай, жагдай" and m.message_id == 1 and m.group == "telegram:c1"
    [t] = load_typos(typos)
    assert t.is_slang and t.correct == "пожалуйста"
    s = load_slang(slang)
    assert s["крч"].full == "короче" and not s["крч"].keep and s["ой"].keep


def test_missing_column(tmp_path: Path) -> None:
    bad = write(tmp_path / "corpus.csv", "source,text\nx,y\n")
    with pytest.raises(ValueError, match="missing columns"):
        load_corpus(bad)


def test_split_puts_one_big_chat_in_test_and_small_in_dev() -> None:
    # Like our Telegram data: four chats capped at 3500 and one small chat.
    sizes = {"tg:a": 3500, "tg:b": 3500, "tg:c": 3500, "tg:d": 3500, "tg:small": 316}
    source_of = dict.fromkeys(sizes, "tg")
    got = assign_splits(sizes, source_of)
    assert sorted(got.values()).count("train") == 3
    assert list(got.values()).count("test") == 1
    assert got["tg:small"] == "dev"


def test_split_is_reproducible_and_grouped() -> None:
    msgs = [
        Message(src, f"g{g}", i, "u", "", f"{src}{g}-{i}")
        for src, n_groups in (("tiktok", 15), ("threads", 11))
        for g in range(n_groups)
        for i in range(5 + g)
    ]
    a, assign_a = split_messages(msgs)
    _, assign_b = split_messages(msgs)
    assert assign_a == assign_b
    for split, items in a.items():
        assert all(assign_a[m.group] == split for m in items)
    assert all(a[s] for s in ("train", "dev", "test"))


def test_drop_test_contexts() -> None:
    msgs = [Message("tg", "c", i, "u", "", t) for i, t in enumerate(["пж  Кел", "калай"])]
    left = drop_test_contexts(msgs, [TypoPair("пж", "пожалуйста", True, "пж кел")])
    assert [m.text for m in left] == ["калай"]
