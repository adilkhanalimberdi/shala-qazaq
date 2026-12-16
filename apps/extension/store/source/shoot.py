"""Chrome Web Store images: the real extension on a made-up chat, talking to the production server.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp --with playwright==1.65.3 \
        python apps/extension/store/source/shoot.py
Writes the four 1280x800 screenshots and the two promo tiles into apps/extension/store/.
The pages are drawn at 640x400 and twice the pixel density, so the extension's own strip and
popup come out large enough to read in the store.
"""

from __future__ import annotations

import functools
import shutil
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

SOURCE = Path(__file__).resolve().parent
STORE = SOURCE.parent
EXTENSION = STORE.parent
STATIC = EXTENSION.parent / "playground" / "static"
PORT = 8792
# A made-up site name: the popup shows it under "On this site".
ORIGIN = "http://chat.test"

KEYS = """<div class="keys">
<span><kbd>Tab</kbd></span><span>take the first one</span>
<span><kbd>Alt</kbd>+<kbd>1</kbd><kbd>2</kbd><kbd>3</kbd></span><span>pick the one you want</span>
<span><kbd>Esc</kbd></span><span>hide them</span>
<span><kbd>⌫</kbd></span><span>undo a fix right after it</span></div>"""
PRIVACY = ("Off until you turn it on.", "One switch per site. Nothing you type is stored.")
POPUP_STAGE = '<div class="popup"><img src="popup.png" alt=""></div>'
FACTS = """<ul class="facts">
<li>Never reads password, card or code fields</li>
<li>Sends only the line you are typing, up to 300 characters</li>
<li>No ads, no trackers, no account</li></ul>"""


def pair(typed: str, fixed: str) -> str:
    return f'<div class="pair"><div class="from">{typed}</div><div>{fixed}</div></div>'


# (file, headline, subline, left-hand proof, what to type, wait after the last key in ms)
SHOTS = [
    (
        "1-letters",
        "Type the way you text.",
        "Kazakh letters come back as you go. Press space and калай turns into қалай.",
        pair("калай жагдай", "<mark>қ</mark>алай жа<mark>ғ</mark>дай"),
        "мен сени жаксы корем ",
        480,  # the moment the changed word still glows
    ),
    (
        "2-suggestions",
        "Suggestions right under the cursor.",
        "Fixes, word endings and the next word, three at a time.",
        KEYS,
        "мен саган",
        1500,
    ),
    (
        "3-slang",
        "Your slang stays yours.",
        "крч stays крч. The full word only shows up as a suggestion, if you want it.",
        pair("бзр жок крч", "бзр жо<mark>қ</mark> крч"),
        "бзр жок крч",
        1500,
    ),
]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        """No request lines in the output."""


def serve(folder: Path) -> ThreadingHTTPServer:
    handler = functools.partial(QuietHandler, directory=str(folder))
    server = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def fill(page: Page, title: str, sub: str, proof: str) -> None:
    page.evaluate(
        "([t, s, p]) => { title.textContent = t; sub.textContent = s; proof.innerHTML = p; }",
        [title, sub, proof],
    )


def type_like_a_person(page: Page, text: str, last_wait: int) -> None:
    """Word by word, with a pause after each space so every correction comes back in time."""
    words = text.split(" ")
    for index, word in enumerate(words):
        page.keyboard.type(word, delay=110)
        if index == len(words) - 1:
            break
        page.wait_for_timeout(500)
        page.keyboard.type(" ")
        is_last_space = index == len(words) - 2 and not words[-1]
        page.wait_for_timeout(last_wait if is_last_space else 900)
    if words[-1]:
        page.wait_for_timeout(last_wait)


def shoot_popup(context, extension_id: str, folder: Path) -> None:
    popup = context.new_page()
    popup.set_viewport_size({"width": 320, "height": 600})
    # Opened as a tab, the popup would see itself as the current site.
    popup.add_init_script(f"chrome.tabs.query = async () => [{{ id: 1, url: '{ORIGIN}/' }}];")
    popup.goto(f"chrome-extension://{extension_id}/popup.html")
    popup.wait_for_timeout(2500)
    height = popup.evaluate("document.body.scrollHeight")
    clip = {"x": 0, "y": 0, "width": 320, "height": height}
    popup.screenshot(path=str(folder / "popup.png"), clip=clip)
    popup.close()


def shoot_screens(folder: Path) -> None:
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(folder / "profile"),
            channel="chromium",
            headless=True,
            viewport={"width": 640, "height": 400},
            device_scale_factor=2,
            args=[
                f"--disable-extensions-except={EXTENSION}",
                f"--load-extension={EXTENSION}",
                f"--host-resolver-rules=MAP chat.test 127.0.0.1:{PORT}",
            ],
        )
        worker = context.service_workers[0] if context.service_workers else None
        worker = worker or context.wait_for_event("serviceworker")
        extension_id = worker.url.split("/")[2]
        worker.evaluate("o => chrome.storage.local.set({sites: {[o]: true}, lang: 'en'})", ORIGIN)
        shoot_popup(context, extension_id, folder)

        page = context.new_page()
        for name, title, sub, proof, text, last_wait in SHOTS:
            page.goto(f"{ORIGIN}/chat.html")
            fill(page, title, sub, proof)
            page.click("#field")
            page.wait_for_timeout(400)
            type_like_a_person(page, text, last_wait)
            print(name, repr(page.input_value("#field")))
            page.screenshot(path=str(STORE / f"screenshot-{name}.png"))

        page.goto(f"{ORIGIN}/chat.html")
        fill(page, *PRIVACY, FACTS)
        page.evaluate(f"stage.innerHTML = {POPUP_STAGE!r}")
        page.wait_for_timeout(500)
        page.screenshot(path=str(STORE / "screenshot-4-privacy.png"))
        context.close()


def shoot_tiles(folder: Path) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 440, "height": 280})
        page.goto(f"http://127.0.0.1:{PORT}/tile.html")
        page.wait_for_timeout(400)
        page.screenshot(path=str(STORE / "promo-small-440x280.png"))
        page = browser.new_page(viewport={"width": 1400, "height": 560})
        page.goto(f"http://127.0.0.1:{PORT}/tile.html")
        page.evaluate("small.hidden = true; wide.hidden = false")
        page.wait_for_timeout(400)
        page.screenshot(path=str(STORE / "promo-marquee-1400x560.png"))
        browser.close()


def main() -> None:
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for name in ("chat.html", "tile.html"):
            shutil.copy(SOURCE / name, folder / name)
        shutil.copy(STATIC / "icon.svg", folder / "icon.svg")
        for font in (STATIC / "fonts").glob("*.woff2"):
            shutil.copy(font, folder / font.name)
        server = serve(folder)
        try:
            shoot_screens(folder)
            shoot_tiles(folder)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
