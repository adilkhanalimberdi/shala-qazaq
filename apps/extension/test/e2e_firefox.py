"""End-to-end check in a real Firefox: the Firefox build of the extension against the stub server.

Not part of CI (it needs Firefox). Selenium fetches geckodriver itself. Run from the repo root:
    uv run --project packages/qazaq_nlp --with selenium==4.54.0 \\
        python apps/extension/test/e2e_firefox.py --shots <folder for screenshots>

The extension is installed as a temporary add-on, which Firefox allows without Mozilla's
signature. Like in e2e.py, the copy is allowed on 127.0.0.1 (the stub server and the test site)
up front: a script cannot click "Allow" in Firefox's own prompt.

WebDriver may not touch extension pages in Firefox, so the copy also gets a test bridge: a
content script on the test site that passes the test's commands to a background hook. Neither
is in the real build. The popup is not driven here; e2e.py checks it in Chromium, and the code
is the same. This file checks what differs in Firefox: the manifest, the background script,
messages, the page script and pages Firefox keeps extensions off.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.firefox.options import Options
from stub_server import FakeEngine, serve

EXTENSION = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXTENSION / "tools"))
from pack import firefox_manifest  # noqa: E402

SETTLE_S = 0.8  # longer than the debounce plus a local answer
# Firefox keeps extensions off the hosts in this pref (addons.mozilla.org by default). The test
# site is also served as `localhost`, which stands in for such a page.
CLOSED_HOST = "localhost"

# Test-only parts of the copy. The hook runs what the bridge passes on; both check the sender.
HOOKS = """
chrome.runtime.onMessage.addListener((message, sender, reply) => {
  if (sender.id !== chrome.runtime.id || !message?.test) return false;
  run(message.test, message.args).then(reply, (error) => reply({ error: String(error) }));
  return true;
});

async function run(command, args) {
  if (command === "set") return chrome.storage.local.set(args);
  if (command === "registered") {
    return (await chrome.scripting.getRegisteredContentScripts()).flatMap((s) => s.matches);
  }
  if (command === "canRun") {
    // What the popup asks: may an extension run a script in this tab?
    const answers = {};
    for (const tab of await chrome.tabs.query({})) {
      if (!tab.url?.startsWith("http")) continue;
      answers[tab.url] = await chrome.scripting
        .executeScript({ target: { tabId: tab.id }, func: () => true })
        .then(() => true, () => false);
    }
    return answers;
  }
  if (command === "pages") return (await chrome.tabs.query({})).map((tab) => tab.url);
  throw new Error(`unknown command ${command}`);
}
"""
BRIDGE = """
window.addEventListener("message", (event) => {
  const command = event.data?.shalaTest;
  if (event.source !== window || !command) return;
  chrome.runtime.sendMessage(command).then((answer) => {
    window.postMessage({ shalaTestReply: event.data.id, answer }, "*");
  });
});
"""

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
    (folder / "test-hooks.js").write_text(HOOKS, "utf-8")
    (folder / "test-bridge.js").write_text(BRIDGE, "utf-8")
    manifest_path = folder / "manifest.json"
    manifest = firefox_manifest(json.loads(manifest_path.read_text("utf-8")))
    # Allowed on the closed host too, so its tab address is visible: Firefox must refuse anyway.
    manifest["host_permissions"] += [LOCAL_PATTERN, f"http://{CLOSED_HOST}/*"]
    manifest["background"]["scripts"].append("test-hooks.js")
    manifest["content_scripts"] = [{"matches": [LOCAL_PATTERN], "js": ["test-bridge.js"]}]
    manifest_path.write_text(json.dumps(manifest, indent=2), "utf-8")
    return folder


def wait_for(condition: Callable[[], bool], seconds: float = 4.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.1)
    return condition()


def command(driver: webdriver.Firefox, name: str, args: object = None) -> object:
    """Run a test command in the background, through the bridge on the test site's tab."""
    return driver.execute_async_script(
        """const [test, args, done] = arguments;
        const id = Math.random();
        addEventListener("message", function answer(event) {
          if (event.data?.shalaTestReply !== id) return;
          removeEventListener("message", answer);
          done(event.data.answer ?? null);
        });
        postMessage({ shalaTest: { test, args }, id }, "*");""",
        name,
        args,
    )


def value_of(driver: webdriver.Firefox, selector: str) -> str:
    return driver.find_element(By.CSS_SELECTOR, selector).get_property("value")


def fresh(driver: webdriver.Firefox, selector: str) -> None:
    field = driver.find_element(By.CSS_SELECTOR, selector)
    driver.execute_script("arguments[0].value = ''; arguments[0].focus();", field)
    field.send_keys(Keys.ESCAPE)


def type_into(driver: webdriver.Firefox, selector: str, text: str) -> None:
    driver.find_element(By.CSS_SELECTOR, selector).send_keys(text)


def fixes_letters(driver: webdriver.Firefox) -> bool:
    """Whether the keyboard runs in the page: a finished word gets its Kazakh letters."""
    fresh(driver, "#textarea")
    type_into(driver, "#textarea", "калай ")
    return wait_for(lambda: value_of(driver, "#textarea") == "қалай ", seconds=1.5)


def run_keyboard(driver: webdriver.Firefox, shots: Path | None) -> None:
    # Started in the open tab a moment after the switch; words typed before that stay as they are.
    started = any(fixes_letters(driver) for _ in range(4))
    check("the open tab starts without a reload; space fixes the word", started)

    fresh(driver, "#textarea")
    type_into(driver, "#textarea", "кал")
    time.sleep(SETTLE_S)
    if shots:
        driver.save_screenshot(str(shots / "firefox-strip.png"))
    type_into(driver, "#textarea", Keys.TAB)
    completed = wait_for(lambda: value_of(driver, "#textarea") == "қалай")
    check("Tab accepts the first item (a completion)", completed)

    fresh(driver, "#editable")
    type_into(driver, "#editable", "менин ")
    editable = driver.find_element(By.ID, "editable")
    fixed = wait_for(lambda: editable.text.replace("\u00a0", " ").strip() == "менің")
    check("a contenteditable field is fixed too", fixed)


def run(shots: Path | None) -> None:
    engine = FakeEngine()
    api, site = serve(engine, 0, 0)
    origin = f"http://127.0.0.1:{site.server_port}"
    with tempfile.TemporaryDirectory() as temp:
        extension = copy_extension(Path(temp))
        options = Options()
        options.add_argument("-headless")
        options.set_preference("extensions.webextensions.restrictedDomains", CLOSED_HOST)
        driver = webdriver.Firefox(options=options)
        driver.set_window_size(900, 640)
        try:
            driver.install_addon(str(extension), temporary=True)
            opened = wait_for(lambda: len(driver.window_handles) > 1)
            check("the first install opens the welcome page", opened)

            driver.switch_to.window(driver.window_handles[0])
            driver.get(origin + "/")
            command(driver, "set", {"server": f"http://127.0.0.1:{api.server_port}"})
            pages = command(driver, "pages")
            check(
                "the welcome page is the extension's own", any("/welcome.html" in p for p in pages)
            )

            fresh(driver, "#textarea")
            type_into(driver, "#textarea", "калай ")
            time.sleep(SETTLE_S)
            check("off by default: nothing changes", value_of(driver, "#textarea") == "калай ")
            check("off by default: nothing is sent", engine.calls == 0)

            command(driver, "set", {"sites": {origin: True}})
            on = wait_for(lambda: command(driver, "registered") == [LOCAL_PATTERN])
            check("the script is registered for this site only", on)
            run_keyboard(driver, shots)

            driver.switch_to.new_window("tab")
            driver.get(origin.replace("127.0.0.1", CLOSED_HOST) + "/")
            driver.switch_to.window(driver.window_handles[0])
            answers = command(driver, "canRun")
            closed = [ok for url, ok in answers.items() if f"//{CLOSED_HOST}:" in url]
            check(
                "a page Firefox keeps extensions off refuses the popup's check", closed == [False]
            )
            ordinary = [ok for url, ok in answers.items() if url.startswith(origin)]
            check("an ordinary page lets the popup's check run", ordinary == [True])

            command(driver, "set", {"sites": {}})
            gone = wait_for(lambda: command(driver, "registered") == [])
            check("turning the site off unregisters the script", gone)
        finally:
            driver.quit()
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
