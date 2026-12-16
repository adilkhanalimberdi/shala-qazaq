import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from pack import EXTENSION, files


def test_zip_has_what_chrome_needs_and_no_tests() -> None:
    names = {p.relative_to(EXTENSION).as_posix() for p in files()}
    assert {"manifest.json", "background.js", "content.js", "popup.html"} <= names
    assert any(n.startswith("lib/") for n in names)
    assert not any(n.startswith(("test/", "tools/")) or n == "package.json" for n in names)
