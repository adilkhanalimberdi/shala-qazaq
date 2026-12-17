"""End-to-end check: the unpacked extension in a real Chromium, against the stub server.

Not part of CI (it downloads a browser). Run from the repo root:
    uv run --project packages/qazaq_nlp --with playwright==1.65.3 \\
        python -m playwright install chromium
    uv run --project packages/qazaq_nlp --with playwright==1.65.3 \\
        python apps/extension/test/e2e.py --shots <folder for screenshots>

The stub server listens on random ports, so a real server on 8765 does not get in the way. The
extension is copied to a temporary folder, and the copy is allowed on 127.0.0.1 up front:
headless Chromium cannot click "Allow" in Chrome's own prompt.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import BrowserContext, Page, Worker, sync_playwright
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from stub_server import FakeEngine, serve

EXTENSION = Path(__file__).resolve().parents[1]
SETTLE_MS = 600  # longer than the debounce plus a local answer

# Patterns carry no port (see sitePattern in lib/settings.js), so this one pattern covers the
# stub API and the test site.
LOCAL_PATTERN = "http://127.0.0.1/*"

failures: list[str] = []


def check(name: str, ok: bool) -> None:
    print(f"{'ok  ' if ok else 'FAIL'} {name}", flush=True)
    if not ok:
        failures.append(name)


def copy_extension(target: Path) -> Path:
    folder = target / "extension"
    shutil.copytree(EXTENSION, folder, ignore=shutil.ignore_patterns("test", "tools"))
    manifest_path = folder / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    manifest["host_permissions"].append(LOCAL_PATTERN)
    manifest_path.write_text(json.dumps(manifest, indent=2), "utf-8")
    return folder


def set_storage(worker: Worker, values: dict) -> None:
    worker.evaluate("values => chrome.storage.local.set(values)", values)


def value_of(page: Page, selector: str) -> str:
    return page.eval_on_selector(
        selector, "e => e.isContentEditable ? e.innerText.replaceAll('\\u00a0', ' ') : e.value"
    )


def wait_value(page: Page, selector: str, expected: str) -> bool:
    try:
        page.wait_for_function(
            """([selector, expected]) => {
                const e = document.querySelector(selector);
                const v = e.isContentEditable ? e.innerText.replaceAll('\\u00a0', ' ') : e.value;
                return v === expected;
            }""",
            arg=[selector, expected],
            timeout=3000,
        )
        return True
    except PlaywrightTimeout:
        print(f"     {selector}: {value_of(page, selector)!r}, expected {expected!r}")
        return False


def fresh(page: Page, selector: str) -> None:
    """Empty a field and put the caret in it (a click could land on the strip over the field)."""
    page.eval_on_selector(
        selector, "e => { if (e.isContentEditable) e.textContent = ''; else e.value = ''; }"
    )
    page.keyboard.press("Escape")
    page.focus(selector)


def run_textarea_checks(page: Page, engine: FakeEngine, shots: Path | None) -> None:
    fresh(page, "#textarea")
    page.keyboard.type("кал")
    page.wait_for_timeout(SETTLE_MS)
    if shots:
        page.screenshot(path=shots / "strip-light.png", clip=strip_clip(page, "#textarea"))
    page.keyboard.press("Tab")
    check("Tab accepts the first item (a completion)", wait_value(page, "#textarea", "қалай"))

    fresh(page, "#textarea")
    page.keyboard.type("кал")
    page.wait_for_timeout(SETTLE_MS)
    page.keyboard.press("Alt+2")
    check("Alt+2 accepts the second item", wait_value(page, "#textarea", "қалайсың"))

    fresh(page, "#textarea")
    page.keyboard.type("кал")
    page.wait_for_timeout(SETTLE_MS)
    page.keyboard.press("Escape")
    page.keyboard.press("Tab")
    check("Esc hides the strip, then Tab moves focus as usual", focused_id(page) != "textarea")

    fresh(page, "#textarea")
    page.keyboard.type("сен калай ")
    check("space fixes the word and keeps the space", wait_value(page, "#textarea", "сен қалай "))
    page.wait_for_timeout(SETTLE_MS)
    if shots:
        page.screenshot(path=shots / "strip-next.png", clip=strip_clip(page, "#textarea"))
    page.keyboard.press("Backspace")
    check("Backspace puts the typed word back", wait_value(page, "#textarea", "сен калай "))
    page.keyboard.press("Backspace")
    check("a second Backspace deletes as usual", wait_value(page, "#textarea", "сен калай"))
    page.keyboard.type(" ")
    page.wait_for_timeout(SETTLE_MS)
    check("a word taken back is not fixed again", value_of(page, "#textarea") == "сен калай ")

    fresh(page, "#textarea")
    page.keyboard.type("менин ")
    wait_value(page, "#textarea", "менің ")
    page.wait_for_timeout(SETTLE_MS)
    page.keyboard.press("Tab")
    check("Tab after a space adds the next word", wait_value(page, "#textarea", "менің жағдай "))

    engine.delay = 0.5
    fresh(page, "#textarea")
    page.keyboard.type("калай жа")
    page.wait_for_timeout(1500)
    engine.delay = 0.0
    late_ok = value_of(page, "#textarea") == "калай жа"
    check("a late answer does not touch text typed since", late_ok)


def run_other_fields(page: Page, engine: FakeEngine) -> None:
    fresh(page, "#input")
    page.keyboard.type("калай ")
    check("works in <input type=text>", wait_value(page, "#input", "қалай "))

    fresh(page, "#editable")
    page.keyboard.type("сен калай ")
    check("works in a contenteditable div", wait_value(page, "#editable", "сен қалай "))
    page.keyboard.press("Backspace")
    check("Backspace undo works in the div", wait_value(page, "#editable", "сен калай "))

    for selector in ("#password", "#email", "#code", "#off"):
        calls = engine.calls
        fresh(page, selector)
        page.keyboard.type("калай ")
        page.wait_for_timeout(SETTLE_MS)
        # An email input trims the space from its value itself.
        unchanged = value_of(page, selector).strip() == "калай"
        check(f"{selector} is left alone and nothing is sent", unchanged and engine.calls == calls)


def focused_id(page: Page) -> str:
    return page.evaluate("document.activeElement?.id ?? ''")


def strip_clip(page: Page, selector: str) -> dict:
    box = page.locator(selector).bounding_box()
    assert box is not None
    return {"x": 0, "y": max(0, box["y"] - 20), "width": 760, "height": box["height"] + 120}


def wait_for(condition: Callable[[], bool], page: Page) -> bool:
    for _ in range(30):
        if condition():
            return True
        page.wait_for_timeout(100)
    return False


def fixes_letters(page: Page) -> bool:
    """Whether the keyboard runs in the page: a finished word gets its Kazakh letters."""
    fresh(page, "#textarea")
    page.keyboard.type("калай ")
    return wait_value(page, "#textarea", "қалай ")


def registered(worker: Worker) -> list[str]:
    scripts = worker.evaluate("() => chrome.scripting.getRegisteredContentScripts()")
    return [match for script in scripts for match in script["matches"]]


def run_site_switch(
    context: BrowserContext,
    worker: Worker,
    extension_id: str,
    page: Page,
    origin: str,
    engine: FakeEngine,
) -> None:
    """The popup's "On this site" switch, as if it was opened on the test site."""
    set_storage(worker, {"paused": False})
    popup = context.new_page()
    # As if opened from the test site's tab: the popup checks that tab can run scripts.
    tab_id = worker.evaluate(f"async () => (await chrome.tabs.query({{url: '{origin}/*'}}))[0].id")
    popup.add_init_script(
        f"chrome.tabs.query = async () => [{{ id: {tab_id}, url: '{origin}/' }}];"
    )
    popup.goto(f"chrome-extension://{extension_id}/popup.html")
    switch = popup.locator("#site")
    wait_for(lambda: switch.is_checked(), popup)
    switch.uncheck()
    off = wait_for(lambda: registered(worker) == [], popup)
    check("turning the site off unregisters the script", off)
    calls = engine.calls
    page.reload()
    fresh(page, "#textarea")
    page.keyboard.type("калай ")
    page.wait_for_timeout(SETTLE_MS)
    quiet = value_of(page, "#textarea") == "калай " and engine.calls == calls
    check("a site turned off is not touched after a reload", quiet)

    switch.check()
    on = wait_for(lambda: registered(worker) == [LOCAL_PATTERN], popup)
    check("turning the site on registers the script again", on)
    pending = worker.evaluate("() => chrome.storage.local.get('pendingSite')")
    check("nothing is left pending after the switch", pending == {})
    page.reload()
    check("a site turned on works after a reload", fixes_letters(page))
    popup.close()


def run_closed_page(context: BrowserContext, worker: Worker, extension_id: str) -> None:
    """A web address Chrome lets no extension run on (its store, an error page): the popup says so
    instead of offering a switch that would do nothing. An error page needs no network."""
    closed = context.new_page()
    # Nothing listens there: the load fails, and Chrome shows its error page in the tab.
    with contextlib.suppress(PlaywrightError):
        closed.goto("http://127.0.0.1:9/")
    url = "http://127.0.0.1:9/"
    # The newest tab: without access to that address the worker cannot filter tabs by it.
    tab_id = worker.evaluate(
        "async () => Math.max(...(await chrome.tabs.query({})).map(t => t.id))"
    )
    popup = context.new_page()
    popup.add_init_script(f"chrome.tabs.query = async () => [{{ id: {tab_id}, url: '{url}' }}];")
    popup.goto(f"chrome-extension://{extension_id}/popup.html")
    switch = popup.locator("#site")
    ready = wait_for(lambda: popup.locator("#site-note").text_content() != "", popup)
    check("a page closed to extensions has no site switch", ready and switch.is_disabled())
    popup.close()
    closed.close()


def run(shots: Path | None) -> None:
    engine = FakeEngine()
    api, site = serve(engine, 0, 0)
    origin = f"http://127.0.0.1:{site.server_port}"
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        extension = copy_extension(Path(temp))
        context: BrowserContext = playwright.chromium.launch_persistent_context(
            str(Path(temp) / "profile"),
            channel="chromium",
            headless=True,
            args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}"],
        )
        worker = context.service_workers[0] if context.service_workers else None
        worker = worker or context.wait_for_event("serviceworker")
        extension_id = worker.url.split("/")[2]
        set_storage(worker, {"server": f"http://127.0.0.1:{api.server_port}", "lang": "ru"})

        page = context.new_page()
        page.goto(origin + "/")
        fresh(page, "#textarea")
        page.keyboard.type("калай ")
        page.wait_for_timeout(SETTLE_MS)
        check("off by default: nothing changes", value_of(page, "#textarea") == "калай ")
        check("off by default: nothing is sent", engine.calls == 0)

        set_storage(worker, {"sites": {origin: True}})
        on = wait_for(lambda: registered(worker) == [LOCAL_PATTERN], page)
        check("the script is registered for this site only", on)
        check("the open tab starts without a reload", fixes_letters(page))
        run_textarea_checks(page, engine, shots)
        run_other_fields(page, engine)

        if shots:
            page.emulate_media(color_scheme="dark")
            fresh(page, "#textarea")
            page.keyboard.type("сен кал")
            page.wait_for_timeout(SETTLE_MS)
            page.screenshot(path=shots / "strip-dark.png", clip=strip_clip(page, "#textarea"))
            page.emulate_media(color_scheme="light")

        set_storage(worker, {"paused": True})
        page.wait_for_timeout(300)
        calls = engine.calls
        fresh(page, "#textarea")
        page.keyboard.type("калай ")
        page.wait_for_timeout(SETTLE_MS)
        paused_ok = value_of(page, "#textarea") == "калай " and engine.calls == calls
        check("pause stops everything", paused_ok)

        popup = context.new_page()
        popup.set_viewport_size({"width": 320, "height": 420})
        popup.goto(f"chrome-extension://{extension_id}/popup.html")
        status = popup.locator("#server-status")
        # Folded away while it works, so the text is there but not drawn.
        connected = wait_for(lambda: status.text_content() == "Подключено.", popup)
        check("popup check says connected", connected)
        check("popup site switch is off on its own page", popup.locator("#site").is_disabled())
        if shots:
            popup.screenshot(path=shots / "popup-light.png", full_page=True)
            popup.emulate_media(color_scheme="dark")
            popup.screenshot(path=shots / "popup-dark.png", full_page=True)
        folded = not popup.locator("#server").is_visible()
        check("popup folds the server away while it works", folded)
        popup.click("#more summary")
        popup.fill("#server", "http://example.com")
        popup.click("button[type=submit]")
        check("popup refuses plain http to another computer", "Нужен адрес" in status.inner_text())
        run_site_switch(context, worker, extension_id, page, origin, engine)
        run_closed_page(context, worker, extension_id)
        context.close()
    api.shutdown()
    site.shutdown()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", type=Path, help="folder for screenshots (not in the repo)")
    args = ap.parse_args()
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    run(args.shots)
    if failures:
        print(f"{len(failures)} failed", flush=True)
        sys.exit(1)
    print("all passed", flush=True)


if __name__ == "__main__":
    main()
