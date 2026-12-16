import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from engine import Engine, Settings
from server import handler

from qazaq_nlp.autocorrect import Autocorrect
from qazaq_nlp.data import SlangEntry
from qazaq_nlp.lexicon import Lexicon
from qazaq_nlp.ngram import NGramModel
from qazaq_nlp.predict import Predictor

TEXTS = ["қалай жағдай", "қалай барасың", "сен қалайсың"] * 5


@pytest.fixture(scope="module")
def engine() -> Engine:
    lexicon = Lexicon.build(TEXTS, TEXTS, {"привет": 0.01, "крч": 0.0})
    model = NGramModel(lexicon.vocabulary(), TEXTS)
    slang = {"крч": SlangEntry("крч", "короче", False)}
    return Engine(Autocorrect(lexicon, slang, language_model=model), Predictor(model))


def test_restores_letters_unless_switched_off(engine: Engine) -> None:
    assert engine.correct("калай", Settings())["result"] == "қалай"
    for off in (Settings(autocorrect=False), Settings(restore_letters=False, fix_typos=False)):
        assert engine.correct("калай", off)["result"] == "калай"


def test_names_and_slang_follow_their_switches(engine: Engine) -> None:
    assert engine.correct("сен Калай", Settings())["reason"] == "keep_name"
    assert engine.correct("сен Калай", Settings(protect_names=False))["result"] == "Қалай"
    assert engine.correct("крч", Settings())["result"] == "крч"
    assert engine.correct("крч", Settings(replace_slang=True))["result"] == "короче"


def test_takes_a_one_letter_guess_for_an_unknown_word(engine: Engine) -> None:
    bold = Settings(one_edit_fix=True)
    assert engine.correct("қалав", bold)["reason"] == "close"
    assert engine.correct("қалав", Settings())["reason"] == "keep_unsure"
    assert engine.correct("қалав", Settings(one_edit_fix=True, fix_typos=False))["reason"] == (
        "keep_unsure"
    )
    assert engine.correct("қзщшв", Settings())["reason"] == "keep_unsure"


def test_strip_offers_completions_and_next_words(engine: Engine) -> None:
    completing = engine.suggest("бар", Settings())["items"]
    assert {"word": "барасың", "kind": "complete"} in completing
    assert engine.suggest("қалай ", Settings())["items"][0]["kind"] == "next"
    assert engine.suggest("қалай ", Settings(next_word=False))["items"] == []


def test_slang_suggestions_are_off_by_default_and_follow_toggle() -> None:
    texts = [
        "бүгін сабаққа блмим барам",
        "бүгін сабаққа блмим келем",
        "мен айтайын крч үйге қайттым",
        "мынау өте ұят кринж болды",
    ] * 4
    slang = {
        "крч": SlangEntry("крч", "короче", "ru"),
        "блмим": SlangEntry("блмим", "білмеймін", "kk"),
        "кринж": SlangEntry("кринж", "стыдно", "mixed"),
    }
    lexicon = Lexicon.build(texts, texts, {"короче": 0.01, "стыдно": 0.01})
    model = NGramModel(lexicon.vocabulary(), texts)
    eng = Engine(Autocorrect(lexicon, slang, language_model=model), Predictor(model), slang=slang)

    # Off by default (and backward-compatible when omitted from Settings.parse).
    assert Settings.parse({}).suggest_slang is False
    assert eng.suggest("короче", Settings())["items"] == []
    assert eng.suggest("бүгін сабаққа ", Settings(next_word=False))["items"] == []

    # On when toggled: reverse slang + context-aware next-word slang, without mutating autocorrect.
    on = Settings(suggest_slang=True)
    assert {"word": "крч", "kind": "complete", "slang": True} in eng.suggest("короче", on)["items"]
    assert {"word": "кринж", "kind": "complete", "slang": True} in eng.suggest("стыдно", on)[
        "items"
    ]
    assert {"word": "блмим", "kind": "complete", "slang": True} in eng.suggest("билмеймин", on)[
        "items"
    ]
    next_items = eng.suggest("бүгін сабаққа ", on)["items"]
    assert any(i["word"] == "блмим" and i["kind"] == "next" and i.get("slang") for i in next_items)
    slang_only = eng.suggest("бүгін сабаққа ", Settings(next_word=False, suggest_slang=True))[
        "items"
    ]
    assert slang_only[0] == {"word": "блмим", "kind": "next", "slang": True}
    # Autocorrect itself never forces slang into the text.
    assert eng.correct("короче", on)["result"] == "короче"

    # Writing without Kazakh letters while suggest_slang is on keeps all strip items plain Cyrillic.
    plain_mode = Settings(autocorrect=False, suggest_slang=True)
    plain_items = eng.suggest("бугин сабакка ер", plain_mode)["items"]
    assert all(not any(ch in "әғқңөұүһі" for ch in item["word"]) for item in plain_items)
    plain_next = eng.suggest("бугин сабакка ", plain_mode)["items"]
    assert plain_next and all(
        not any(ch in "әғқңөұүһі" for ch in item["word"]) for item in plain_next
    )
    # Russian typo fixes still work in hints + slang mode, and Latin words do not trigger slang.
    assert {"word": "короче", "kind": "fix"} in eng.suggest("корочч", plain_mode)["items"]
    assert eng.suggest("экзамен python", plain_mode)["items"] == []

    # With autocorrect + restore_letters on, completions keep consistent Kazakh letters.
    with_restore = eng.suggest("бар", Settings(autocorrect=True, suggest_slang=True))["items"]
    assert any(i["word"] == "барам" or "ң" in i["word"] for i in with_restore)

    # Merging never drops the #1 slang item even when it overlaps past truncation cutoff.
    from engine import _merge_slang

    items = [
        {"word": "w1", "kind": "next"},
        {"word": "w2", "kind": "next"},
        {"word": "блмим", "kind": "next"},
    ]
    merged = _merge_slang(items, ["блмим", "крч"], "next", 3)
    assert [i["word"] for i in merged] == ["w1", "блмим", "крч"]
    assert [i["word"] for i in _merge_slang(items, ["блмим"], "next", 1)] == ["w1"]


@pytest.mark.parametrize(
    "bad", [None, {"x": 1}, {"autocorrect": 1}, {"suggest_slang": 1}, {"margin": 9}, {"count": 0}]
)
def test_bad_settings_are_rejected(bad: object) -> None:
    with pytest.raises(ValueError, match="settings"):
        Settings.parse(bad)


def test_server_answers_and_refuses(engine: Engine) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(engine))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/api/correct"

    def post(body: dict, **headers: str) -> dict:
        headers = {"Content-Type": "application/json", **headers}
        request = urllib.request.Request(url, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310
            return json.load(response)

    try:
        font = url.replace("/api/correct", "/fonts/inter-cyrillic-ext.woff2")
        with urllib.request.urlopen(font, timeout=5) as response:  # noqa: S310
            assert response.read()[:4] == b"wOF2"
        assert post({"text": "калай", "settings": {}})["result"] == "қалай"
        for body, headers in (({"text": 1, "settings": {}}, {}), ({}, {"Host": "evil.test"})):
            with pytest.raises(urllib.error.HTTPError):
                post(body, **headers)
    finally:
        server.shutdown()


def test_text_pages_icons_and_their_files_are_served(engine: Engine) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(engine))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def get(path: str) -> str:
        with urllib.request.urlopen(base + path, timeout=5) as response:  # noqa: S310
            return response.read().decode()

    try:
        pages = (("/privacy", "/privacy.js", "300"), ("/about", "/about.js", "1 379"))
        for path, script, text in pages:
            page = get(path)
            assert text in page and f'src="{script}"' in page and get(script)
            assert 'href="/page.css"' in page and 'src="/page.js"' in page
        assert get("/page.css") and get("/page.js")
        home = get("/")
        assert 'href="/privacy"' in home and 'href="/about"' in home
        for path in ("/lang.js", "/texts.js", "/languages.css", "/letters.js"):
            assert f'"{path}"' in home and get(path)
        for path in ("/icon.svg", "/icon-32.png", "/icon-180.png", "/favicon.ico"):
            with urllib.request.urlopen(base + path, timeout=5) as response:  # noqa: S310
                assert response.headers["Content-Type"].startswith("image/")
        # Store link checks use HEAD: a page answers 200 with its length and no body.
        for path in ("/", "/privacy"):
            head = urllib.request.Request(base + path, method="HEAD")  # noqa: S310
            with urllib.request.urlopen(head, timeout=5) as response:  # noqa: S310
                assert response.status == 200 and int(response.headers["Content-Length"]) > 0
                assert response.read() == b""
    finally:
        server.shutdown()


@pytest.mark.parametrize("page", ["privacy", "about"])
def test_text_page_has_every_text_in_three_languages(page: str) -> None:
    static = Path(__file__).parent / "static"
    keys = set(re.findall(r'data-text="(\w+)"', (static / f"{page}.html").read_text("utf-8")))
    script = (static / f"{page}.js").read_text("utf-8")
    blocks = re.split(r"^  (kk|ru|en): \{$", script, flags=re.M)
    languages = dict(zip(blocks[1::2], blocks[2::2], strict=True))
    assert set(languages) == {"kk", "ru", "en"} and keys
    for block in languages.values():
        assert keys | {"pageTitle", "languages"} == set(re.findall(r"^    (\w+):", block, re.M))


@pytest.mark.parametrize(
    ("public", "model"), [(False, "full"), (True, "public"), (False, "shared")]
)
def test_health_says_which_models_run(engine: Engine, public: bool, model: str) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler(engine, public=public, model=model))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            assert json.load(response) == {"ok": True, "public": public, "model": model}
        foreign = urllib.request.Request(url, headers={"Host": "evil.test"})
        with pytest.raises(urllib.error.HTTPError, match="404"):
            urllib.request.urlopen(foreign, timeout=5)  # noqa: S310
    finally:
        server.shutdown()


def test_host_names_and_dotted_suffixes() -> None:
    from server import host_allowed

    allowed = ("127.0.0.1", ".hf.space")
    assert host_allowed("127.0.0.1", allowed)
    assert host_allowed("name-user.hf.space", allowed)
    assert not host_allowed("evil.com", allowed)
    assert not host_allowed("hf.space.evil.com", allowed)


def test_engine_loads_a_saved_keyboard(tmp_path) -> None:
    from qazaq_nlp.export import save_keyboard
    from qazaq_nlp.keyboard import build_autocorrect, build_predictor

    texts = ["қалай жағдай", "қалай барасың", "сен қалайсың"] * 25
    ru = {"привет": 0.01}
    autocorrect = build_autocorrect(texts, texts, ru, {}, {})
    save_keyboard(
        tmp_path / "models" / "keyboard.json.gz", autocorrect, build_predictor(texts, texts, ru)
    )
    (tmp_path / "models" / "ru_freq.json").write_text(json.dumps(ru), "utf-8")
    (tmp_path / "processed").mkdir()
    (tmp_path / "processed" / "slang.csv").write_text("short,full,lang\n", "utf-8")
    loaded = Engine.from_file(tmp_path / "models" / "keyboard.json.gz", tmp_path)
    assert loaded.correct("калай", Settings())["result"] == "қалай"
    assert loaded.suggest("қалай ", Settings())["items"]
