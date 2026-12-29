"""In-memory latency windows (D235). stdlib only, monotonic clocks, thread/async safe, tiny overhead.

Observation only: nothing here feeds a trading decision. Samples are milliseconds (float)."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

WINDOW = 300


def _pct(sorted_vals: list[float], q: float) -> float:
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


class LatencyBoard:
    def __init__(self, window: int = WINDOW) -> None:
        self._window = window
        self._lock = threading.Lock()
        self._m: dict[str, deque[float]] = {}

    def record(self, metric: str, ms: float) -> None:
        if ms != ms or ms < 0:  # NaN / negative: ignore, never raise
            return
        with self._lock:
            d = self._m.get(metric)
            if d is None:
                d = self._m[metric] = deque(maxlen=self._window)
            d.append(float(ms))

    @contextmanager
    def timer(self, metric: str) -> Iterator[None]:
        t0 = time.monotonic()
        try:
            yield
        finally:
            self.record(metric, (time.monotonic() - t0) * 1000.0)

    def snapshot(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            copy = {k: list(v) for k, v in self._m.items()}
        out: dict[str, dict[str, Any]] = {}
        for k, vals in copy.items():
            if not vals:
                continue
            s = sorted(vals)
            out[k] = {
                "count": len(vals),
                "p50": round(_pct(s, 0.5), 2),
                "p95": round(_pct(s, 0.95), 2),
                "max": round(s[-1], 2),
                "last": round(vals[-1], 2),
            }
        return out


BOARD = LatencyBoard()  # process-wide; one app per process (tests use LatencyBoard() directly)


def record(metric: str, ms: float) -> None:
    BOARD.record(metric, ms)


def timer(metric: str) -> Any:
    return BOARD.timer(metric)
