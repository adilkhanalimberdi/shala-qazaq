"""Local page for trying the keyboard.

Usage (from the repo root):
    uv run --project packages/qazaq_nlp python apps/playground/server.py

Then open http://127.0.0.1:8765. It listens on this computer only and logs no text.

For a public copy (`--public` models without chats, see `build_public_bundle.py`):
    python server.py --public --host 0.0.0.0 --port 7860 --allow-host .hf.space
or with a saved shareable model (`--model`, see `build_public_bundle.py --shared`):
    python server.py --model data/models/keyboard.json.gz --host 0.0.0.0 --port 7860 ...
"""

from __future__ import annotations

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from engine import Engine, Settings

STATIC = Path(__file__).parent / "static"
FILES = {
    "/": ("index.html", "text/html"),
    "/app.css": ("app.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/letters.js": ("letters.js", "text/javascript"),
    "/texts.js": ("texts.js", "text/javascript"),
    "/lang.js": ("lang.js", "text/javascript"),
    "/languages.css": ("languages.css", "text/css"),
    "/about": ("about.html", "text/html"),
    "/about.js": ("about.js", "text/javascript"),
    "/privacy": ("privacy.html", "text/html"),
    "/privacy.js": ("privacy.js", "text/javascript"),
    "/page.css": ("page.css", "text/css"),
    "/page.js": ("page.js", "text/javascript"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/icon-32.png": ("icon-32.png", "image/png"),
    "/icon-180.png": ("icon-180.png", "image/png"),
    # Some browsers and bots ask for this path without reading the page; a PNG works there too.
    "/favicon.ico": ("icon-32.png", "image/png"),
    **{
        f"/fonts/inter-{subset}.woff2": (f"fonts/inter-{subset}-wght-normal.woff2", "font/woff2")
        for subset in ("latin", "cyrillic", "cyrillic-ext")
    },
}
MAX_TEXT = 2000
MAX_BODY = 20_000


LOCAL_HOSTS = ("127.0.0.1", "localhost")


def host_allowed(host: str, allowed: tuple[str, ...]) -> bool:
    """`allowed` has names, and suffixes that start with a dot (`.hf.space`)."""
    return any(host == name or (name.startswith(".") and host.endswith(name)) for name in allowed)


def handler(
    engine: Engine,
    hosts: tuple[str, ...] = LOCAL_HOSTS,
    public: bool = False,
    model: str = "full",
) -> type[BaseHTTPRequestHandler]:
    """`public`: the models were built without the chats. `model`: full, public or shared (the
    common language of the chats, `qazaq_nlp.share`). `/api/health` tells clients both."""
    actions = {"/api/correct": engine.correct, "/api/suggest": engine.suggest}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

        def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
            self.send_response(status)
            binary = content_type.startswith(("font/", "image/png"))
            charset = "" if binary else "; charset=utf-8"
            self.send_header("Content-Type", content_type + charset)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: HTTPStatus, data: dict) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

        def _local(self) -> bool:
            """A page from another site must not reach the models through a rebound name."""
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            return host_allowed(host, hosts)

        def do_GET(self) -> None:
            if self._local() and self.path == "/api/health":
                return self._json(HTTPStatus.OK, {"ok": True, "public": public, "model": model})
            if not self._local() or self.path not in FILES:
                return self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            name, content_type = FILES[self.path]
            self._send(HTTPStatus.OK, (STATIC / name).read_bytes(), content_type)

        # Link checkers (the Chrome Web Store, Search Console) ask with HEAD: the same answer
        # as GET, without the body.
        do_HEAD = do_GET

        def do_POST(self) -> None:
            action = actions.get(self.path)
            if not self._local() or action is None:
                return self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
            if self.headers.get("Content-Type") != "application/json":
                return self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "content_type"})
            try:
                length = int(self.headers.get("Content-Length", ""))
                if not 0 < length <= MAX_BODY:
                    raise ValueError("length")
                body = json.loads(self.rfile.read(length))
                text = body["text"]
                if not isinstance(text, str) or len(text) > MAX_TEXT:
                    raise ValueError("text")
                settings = Settings.parse(body["settings"])
            except (ValueError, KeyError, TypeError):
                return self._json(HTTPStatus.BAD_REQUEST, {"error": "bad_request"})
            self._json(HTTPStatus.OK, action(text, settings))

    return Handler


def kind(args: argparse.Namespace) -> str:
    """Which model the server runs, for `/api/health`."""
    return "shared" if args.model else "public" if args.public else "full"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1", help="0.0.0.0 only for a public copy")
    ap.add_argument("--allow-host", action="append", default=[], help="more Host names")
    ap.add_argument("--public", action="store_true", help="models without the chats")
    ap.add_argument("--model", type=Path, help="a keyboard saved by qazaq_nlp.export")
    args = ap.parse_args()
    print("loading the models, about a minute...", flush=True)
    if args.model:
        engine = Engine.from_file(args.model, args.data)
    else:
        engine = Engine.load(args.data, args.public)
    hosts = (*LOCAL_HOSTS, *args.allow_host)
    server = ThreadingHTTPServer(
        (args.host, args.port), handler(engine, hosts, args.public, kind(args))
    )
    print(f"open http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
