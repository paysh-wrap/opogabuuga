"""Keep Windows from going to sleep while Paytience runs (a sleeping PC drops the TradingView feed and the broker link).

Stdlib only. Windows: SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED) from ONE long-lived daemon thread
(the flag belongs to the calling thread, so that thread must stay alive). The display may still turn off; only SYSTEM
sleep is blocked. Other systems: no-op. Never raises."""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001

_started = threading.Event()


def _set_state(flags: int) -> int:  # pragma: no cover - Windows only
    import ctypes

    return int(ctypes.windll.kernel32.SetThreadExecutionState(flags))  # type: ignore[attr-defined,unused-ignore]


def start(set_state: Callable[[int], int] | None = None, win: bool | None = None) -> bool:
    """Start the keep-awake thread once. Returns True when it was started (False: not Windows / already running)."""
    on_windows = (sys.platform == "win32") if win is None else win
    if not on_windows or _started.is_set():
        return False
    call = set_state or _set_state
    _started.set()
    stop = threading.Event()

    def hold() -> None:
        try:
            call(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
            while not stop.wait(60):  # re-assert every minute in case another program cleared it
                call(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        except Exception:  # never stop the app over this
            _started.clear()

    threading.Thread(target=hold, name="keep-awake", daemon=True).start()
    return True
