from __future__ import annotations

import time
from collections import deque


class SlidingWindowLimiter:
    """In-process limiter, the cheap first line of defence before the database.
    The durable per-device and per-IP limits live in the api.* SQL functions."""

    def __init__(self, limit: int, window_seconds: float, max_keys: int = 50_000) -> None:
        self.limit = limit
        self.window = window_seconds
        self.max_keys = max_keys
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        if len(self._hits) >= self.max_keys:
            self._purge(current)
        hits = self._hits.setdefault(key, deque())
        while hits and current - hits[0] > self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return False
        hits.append(current)
        return True

    def _purge(self, now: float) -> None:
        stale = [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]
        for k in stale:
            del self._hits[k]
        if len(self._hits) >= self.max_keys:
            self._hits.clear()
