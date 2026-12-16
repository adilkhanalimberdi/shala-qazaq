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


@pytest.mark.parametrize("bad", [None, {"x": 1}, {"autocorrect": 1}, {"margin": 9}, {"count": 0}])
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
