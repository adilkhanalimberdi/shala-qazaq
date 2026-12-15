"""A stand-in for the playground server: the real HTTP handler with a tiny fake engine.

No model and no data are needed, so the extension can be tried and tested anywhere.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python apps/extension/test/stub_server.py

The API listens on http://127.0.0.1:8765 (where the extension looks by default) and a test
page with every kind of field on http://127.0.0.1:8766. Turn the extension on for that page in
its popup and type `калай `, `менин ` or `кал`.
"""

from __future__ import annotations

import argparse
import contextlib
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PLAYGROUND = Path(__file__).resolve().parents[2] / "playground"
sys.path.insert(0, str(PLAYGROUND))

from engine import Settings, split_last_word  # noqa: E402
from server import handler  # noqa: E402

PAGE = Path(__file__).with_name("page.html")

# Canned answers in the spirit of the real keyboard.
FIXES = {"калай": "қалай", "менин": "менің", "жагдай": "жағдай", "бугин": "бүгін"}
WORDS = ["қалай", "қалайсың", "қала", "жағдай", "жақсы", "менің", "бүгін", "сәлем"]
NEXT = ["жағдай", "жақсы", "сен"]
# Kazakh letters written the Russian way, as people type them.
PLAIN = str.maketrans("қғңүұәіөһ", "кгнууаиох")


class FakeEngine:
    """Answers like `engine.Engine`, from the lists above. Counts calls for the tests."""

    def __init__(self) -> None:
        self.delay = 0.0  # seconds; a slow server shows races with fast typing
        self.calls = 0

    def _word(self, text: str) -> str:
        self.calls += 1
        time.sleep(self.delay)
        tokens, index = split_last_word(text)
        return "" if index is None else tokens[index].text

    def correct(self, text: str, settings: Settings) -> dict:
        word = self._word(text)
        fixed = FIXES.get(word.lower())
        if fixed and settings.autocorrect:
            return {"word": word, "result": fixed, "reason": "letters", "options": [fixed]}
        reason = "keep_known" if word else "keep_off"
        return {"word": word, "result": word, "reason": reason, "options": []}

    def suggest(self, text: str, settings: Settings) -> dict:
        word = self._word(text)
        if not word:
            items = [{"word": w, "kind": "next"} for w in NEXT]
            return {"word": "", "result": "", "reason": "", "items": items[: settings.count]}
        fixed = FIXES.get(word.lower())
        items = [{"word": fixed, "kind": "fix"}] if fixed else []
        stem = word.lower().translate(PLAIN)
        for candidate in WORDS:
            if candidate.translate(PLAIN).startswith(stem) and candidate not in (fixed, word):
                items.append({"word": candidate, "kind": "complete"})
        result = fixed or word
        reason = "letters" if fixed else "keep_known"
        return {"word": word, "result": result, "reason": reason, "items": items[: settings.count]}


class PageHandler(BaseHTTPRequestHandler):
    """Serves the test page at `/` and nothing else."""

    def log_message(self, *args) -> None:
        pass

    def do_GET(self) -> None:
        if self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = PAGE.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # As strict as a real site can be: the strip must still work.
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'")
        self.end_headers()
        self.wfile.write(body)


def serve(
    engine: FakeEngine, port: int, page_port: int, public: bool = False
) -> tuple[ThreadingHTTPServer, ThreadingHTTPServer]:
    """Start the API and the page in background threads; port 0 picks a free one."""
    api = ThreadingHTTPServer(("127.0.0.1", port), handler(engine, public=public))
    page = ThreadingHTTPServer(("127.0.0.1", page_port), PageHandler)
    for server in (api, page):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    return api, page


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--page-port", type=int, default=8766)
    ap.add_argument("--public", action="store_true", help="say so in /api/health")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds per answer")
    args = ap.parse_args()
    engine = FakeEngine()
    engine.delay = args.delay
    api, page = serve(engine, args.port, args.page_port, args.public)
    print(f"API on http://127.0.0.1:{api.server_port}", flush=True)
    print(f"test page on http://127.0.0.1:{page.server_port}", flush=True)
    with contextlib.suppress(KeyboardInterrupt):
        threading.Event().wait()


if __name__ == "__main__":
    main()
