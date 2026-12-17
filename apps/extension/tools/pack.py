"""Zip the extension for the Chrome Web Store and for Firefox: only the files a browser needs,
no tests or tools.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python apps/extension/tools/pack.py
Writes dist/shala-qazaq-extension-<version>.zip (Chrome) and
dist/shala-qazaq-extension-<version>-firefox.zip (addons.mozilla.org).

The code is the same for both; only the manifest differs (`firefox_manifest`).
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

EXTENSION = Path(__file__).resolve().parents[1]
ROOT = EXTENSION.parents[1]
PARTS = (
    "manifest.json",
    "background.js",
    "content.js",
    "theme.css",
    "popup.html",
    "popup.css",
    "popup.js",
    "welcome.html",
    "welcome.css",
    "welcome.js",
)
FOLDERS = ("content", "lib", "icons", "fonts")

# The add-on's id on addons.mozilla.org. It can never change once the add-on is published.
FIREFOX_ID = "shala-qazaq@alimberdi.tech"
# The first versions that ask the user's consent for the data an add-on sends
# (data_collection_permissions): with them no consent screen of our own is needed.
FIREFOX_MIN_VERSION = "140.0"
# No `gecko_android` key: with it AMO marks the add-on for Firefox for Android and locks that
# choice. The extension is not checked on phones, so it is offered on desktop only.
# What leaves the browser, in Mozilla's words, the same two kinds as in the Chrome Web Store form:
# the line being typed is a chat message being written ("personalCommunications"), read from a
# field on the page ("websiteContent"). The server keeps none of it, but sending counts too.
FIREFOX_DATA = ["personalCommunications", "websiteContent"]


def files() -> list[Path]:
    """What goes into the zip, in a fixed order."""
    found = [EXTENSION / name for name in PARTS]
    for folder in FOLDERS:
        found += sorted(p for p in (EXTENSION / folder).rglob("*") if p.is_file())
    return found


def firefox_manifest(manifest: dict) -> dict:
    """The Chrome manifest as Firefox wants it.

    Firefox runs the background as a script, not a service worker, needs the add-on's id and
    the data it sends, and does not know `minimum_chrome_version`.
    """
    out = {k: v for k, v in manifest.items() if k != "minimum_chrome_version"}
    background = manifest["background"]
    out["background"] = {"scripts": [background["service_worker"]], "type": background["type"]}
    out["browser_specific_settings"] = {
        "gecko": {
            "id": FIREFOX_ID,
            "strict_min_version": FIREFOX_MIN_VERSION,
            "data_collection_permissions": {"required": FIREFOX_DATA},
        },
    }
    return out


def write_zip(out: Path, manifest: dict) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        for path in files():
            if path.name != "manifest.json":
                archive.write(path, path.relative_to(EXTENSION).as_posix())
    print(f"{out}: {out.stat().st_size / 1e3:.0f} kB")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unpacked", action="store_true", help="also unpack each zip next to it")
    args = ap.parse_args()
    manifest = json.loads((EXTENSION / "manifest.json").read_text("utf-8"))
    name = f"shala-qazaq-extension-{manifest['version']}"
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for out, browser_manifest in (
        (dist / f"{name}.zip", manifest),
        (dist / f"{name}-firefox.zip", firefox_manifest(manifest)),
    ):
        write_zip(out, browser_manifest)
        if args.unpacked:
            folder = out.with_suffix("")
            with zipfile.ZipFile(out) as archive:
                archive.extractall(folder)
            print(f"  unpacked: {folder}")


if __name__ == "__main__":
    main()
