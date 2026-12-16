"""Zip the extension for the Chrome Web Store: only the files Chrome needs, no tests or tools.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python apps/extension/tools/pack.py
Writes dist/shala-qazaq-extension-<version>.zip.
"""

from __future__ import annotations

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


def files() -> list[Path]:
    """What goes into the zip, in a fixed order."""
    found = [EXTENSION / name for name in PARTS]
    for folder in FOLDERS:
        found += sorted(p for p in (EXTENSION / folder).rglob("*") if p.is_file())
    return found


def main() -> None:
    version = json.loads((EXTENSION / "manifest.json").read_text("utf-8"))["version"]
    out = ROOT / "dist" / f"shala-qazaq-extension-{version}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files():
            archive.write(path, path.relative_to(EXTENSION).as_posix())
    print(f"{out}: {out.stat().st_size / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
