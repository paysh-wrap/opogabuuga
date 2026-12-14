"""Paytience CLIENT launcher (design 2026-12-07, Plan 2).

A thin, engine-free client. It starts NO local backend and contains NO strategy engine: it simply opens the
owner's hosted Paytience server in the browser. All decisions run on that server; the customer's NinjaTrader
AnkhReflect add-on connects to the same server over wss://. The server address comes from PAYTIENCE_SERVER_URL
or a bundled client.json written at build time.

D239: also runs a 127.0.0.1-only add-on setup helper (desktop/ankh_helper.py) for the hidden client-setup card.

Stdlib only. Deliberately pulls in none of the backend package — the engine must never ship in this build.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import webbrowser
from collections.abc import Mapping
from pathlib import Path


def _bundle_dir() -> Path:
    # When frozen by PyInstaller, data files live under sys._MEIPASS; otherwise next to this file.
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def load_client_config(bundle_dir: Path | None = None) -> dict[str, str]:
    path = (bundle_dir or _bundle_dir()) / "client.json"
    if path.exists():
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    return {}


def resolve_server_url(config: Mapping[str, str], env: Mapping[str, str]) -> str:
    """Server URL precedence: PAYTIENCE_SERVER_URL env > client.json server_url. No default — fail loudly."""
    url = (env.get("PAYTIENCE_SERVER_URL") or config.get("server_url") or "").strip()
    if not url:
        raise SystemExit(
            "No Paytience server configured. Set PAYTIENCE_SERVER_URL or ship a client.json with server_url."
        )
    return url


HELPER_MINUTES = 30  # D239: the local add-on setup helper stays up this long after launch, then the app exits


def open_url(url: str, port: int, token: str) -> str:
    """Server URL + a fragment telling the page where the local add-on helper is (fragments never reach the server)."""
    return f"{url.rstrip('/')}/#ankh={port}.{token}"


def main() -> int:
    import time

    from ankh_helper import Helper

    url = resolve_server_url(load_client_config(), os.environ)
    helper = Helper(url, _bundle_dir())
    port = helper.start()
    print(f"Paytience client — opening {url}", flush=True)
    print(f"(Add-on setup helper ready for {HELPER_MINUTES} minutes; you can close this window when done.)", flush=True)
    webbrowser.open(open_url(url, port, helper.token))
    with contextlib.suppress(KeyboardInterrupt):
        time.sleep(HELPER_MINUTES * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
