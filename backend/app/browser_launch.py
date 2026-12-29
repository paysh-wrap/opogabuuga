"""Open the app in the owner's preferred browser instead of whatever Windows has as default (Edge).

Stdlib only; start.py loads this file by path, the desktop app imports it. Order: PAYTIENCE_BROWSER (a full path to any
browser .exe, owner override) -> Google Chrome -> DuckDuckGo browser -> the system default. Never raises: a browser that
cannot be started falls through to the next one, and the last resort is `webbrowser.open`."""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from collections.abc import Callable, Iterable
from pathlib import Path


def _win_app_path(exe: str) -> str | None:
    """Registered location of `exe` (HKCU/HKLM App Paths), the way Windows itself finds Chrome."""
    if sys.platform != "win32":
        return None
    import winreg  # pragma: no cover - Windows only

    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):  # pragma: no cover
        try:
            with winreg.OpenKey(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                v, _ = winreg.QueryValueEx(k, "")
                if v and Path(str(v)).exists():
                    return str(v)
        except OSError:
            continue
    return None  # pragma: no cover


def _env_paths(env: dict[str, str], *parts: tuple[str, str]) -> list[str]:
    out = []
    for var, tail in parts:
        base = env.get(var)
        if base:
            out.append(str(Path(base).joinpath(*tail.split("\\"))))
    return out


def candidates(env: dict[str, str] | None = None, win: bool | None = None) -> list[tuple[str, str]]:
    """(name, executable path) in preference order; only paths that exist."""
    env = dict(os.environ) if env is None else env
    win = (sys.platform == "win32") if win is None else win
    found: list[tuple[str, str]] = []
    own = env.get("PAYTIENCE_BROWSER", "").strip().strip('"')
    if own and Path(own).exists():
        found.append(("PAYTIENCE_BROWSER", own))
    if win:
        chrome = [
            _win_app_path("chrome.exe"),
            *_env_paths(
                env,
                ("PROGRAMFILES", r"Google\Chrome\Application\chrome.exe"),
                ("PROGRAMFILES(X86)", r"Google\Chrome\Application\chrome.exe"),
                ("LOCALAPPDATA", r"Google\Chrome\Application\chrome.exe"),
            ),
        ]
        ddg = [
            _win_app_path("DuckDuckGo.exe"),
            *_env_paths(
                env,
                ("LOCALAPPDATA", r"DuckDuckGo\DuckDuckGo.exe"),
                ("LOCALAPPDATA", r"Programs\DuckDuckGo\DuckDuckGo.exe"),
                ("PROGRAMFILES", r"DuckDuckGo\DuckDuckGo.exe"),
            ),
        ]
    else:
        chrome = [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
        ddg = [shutil.which("duckduckgo"), shutil.which("duckduckgo-browser")]
    for name, paths in (("Chrome", chrome), ("DuckDuckGo", ddg)):
        for p in paths:
            if p and Path(p).exists():
                found.append((name, p))
                break
    return found


def open_url(
    url: str,
    spawn: Callable[[list[str]], object] | None = None,
    options: Iterable[tuple[str, str]] | None = None,
    fallback: Callable[[str], object] = webbrowser.open,
) -> str:
    """Open `url`; returns the name of the browser used ('default' = the system default). Never raises."""
    # D261: never the app's cwd (inside _internal): an open browser would block every update
    start = spawn or (
        lambda argv: subprocess.Popen(argv, stdin=subprocess.DEVNULL, close_fds=True, cwd=tempfile.gettempdir())  # noqa: S603
    )
    for name, exe in candidates() if options is None else options:
        try:
            start([exe, url])
            return name
        except (OSError, subprocess.SubprocessError):
            continue
    with contextlib.suppress(Exception):  # never stop the app because no browser opened
        fallback(url)
    return "default"
