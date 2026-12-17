import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pack import EXTENSION, FIREFOX_ID, files, firefox_manifest


def test_zip_has_what_chrome_needs_and_no_tests() -> None:
    names = {p.relative_to(EXTENSION).as_posix() for p in files()}
    assert {"manifest.json", "background.js", "content.js", "popup.html"} <= names
    assert any(n.startswith("lib/") for n in names)
    assert not any(n.startswith(("test/", "tools/")) or n == "package.json" for n in names)


def test_firefox_manifest_runs_the_same_code() -> None:
    chrome = json.loads((EXTENSION / "manifest.json").read_text("utf-8"))
    firefox = firefox_manifest(chrome)
    assert firefox["background"] == {"scripts": ["background.js"], "type": "module"}
    gecko = firefox["browser_specific_settings"]["gecko"]
    assert gecko["id"] == FIREFOX_ID
    assert gecko["data_collection_permissions"]["required"]
    assert "minimum_chrome_version" not in firefox
    same = {k for k in chrome if k not in ("background", "minimum_chrome_version")}
    assert all(firefox[k] == chrome[k] for k in same)
