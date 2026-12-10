"""Pembatas percobaan login/daftar sederhana per proses.

Satu server, satu worker: cukup sliding window di memori. Kalau nanti jalan
lebih dari satu worker, batas ini menjadi per worker, bukan global.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindow:
    def __init__(self, limit: int, window: float) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _trim(self, hits: deque[float], now: float) -> None:
        while hits and hits[0] <= now - self.window:
            hits.popleft()

    def blocked(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            self._trim(hits, now)
            return len(hits) >= self.limit

    def record(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            self._trim(hits, now)
            hits.append(now)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            self._trim(hits, now)
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


# Login: hanya percobaan gagal yang dihitung, supaya login normal tidak
# terkunci. Batas per IP dan per email.
login_limiter = SlidingWindow(5, 300)
# Daftar: setiap percobaan dihitung, karena endpoint publik ini memicu hash.
register_limiter = SlidingWindow(5, 300)


def reset() -> None:
    login_limiter.reset()
    register_limiter.reset()
