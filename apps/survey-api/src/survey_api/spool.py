"""Fallback for answers that arrive while the database is unreachable
(Neon waking up, network blip). The answer is appended to a local
JSON-lines file and replayed later with `survey-manage replay-spool`,
so nobody's typing is lost."""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path


class Spool:
    def __init__(self, directory: str | None) -> None:
        self.path = Path(directory) / "responses.jsonl" if directory else None
        self._lock = threading.Lock()

    @property
    def enabled(self) -> bool:
        return self.path is not None

    def write(self, record: dict[str, object]) -> None:
        if self.path is None:
            raise RuntimeError("spool disabled")
        line = json.dumps(
            {**record, "spooled_at": datetime.now(UTC).isoformat()}, ensure_ascii=False
        )
        with self._lock:
            fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            try:
                os.write(fd, (line + "\n").encode())
                os.fsync(fd)
            finally:
                os.close(fd)
