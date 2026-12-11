#!/usr/bin/env python3
"""Paytience one-click launcher (Mac / Windows / Linux). Needs only Python 3.11+ and Node 18+ installed.

First run: installs everything, creates your secret keys (.env), sets up the database, asks once for your dashboard
password, installs TradingAgents + Vibe-Trading, builds the UI. Every run: starts the app and opens http://127.0.0.1:8000.
Usage:  python3 start.py            (or double-click start.command on Mac / start.bat on Windows)
        python3 start.py --no-browser
        python3 start.py --phone        (also reachable from your phone on the same Wi-Fi → install as an app)
Uses only the Python standard library. Never stores your password (only its hash, in the local database)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
WIN = os.name == "nt"
VPY = ROOT / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")
TA_PY = ROOT / ".venv-ta" / ("Scripts/python.exe" if WIN else "bin/python")
VT_PY = ROOT / ".venv-vt" / ("Scripts/python.exe" if WIN else "bin/python")
VT_PIN = "vibe-trading-ai[anthropic]==0.1.19"  # HKUDS/Vibe-Trading — second AI opinion (D53)
# D234: TradingAgents = the tip of branch bias.track_branch (0.7.x, the Python line) at every launch - no fixed pin.
URL = "http://127.0.0.1:8000"
USERNAME = "PayDay"


def say(msg: str) -> None:
    print(f"\n▶ {msg}", flush=True)


def run(cmd: list[str], cwd: Path = ROOT, **kw: object) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, **kw)  # type: ignore[call-overload]


def install_tradingagents() -> None:
    """D234: install the newest TradingAgents of the Python line (staged, smoke-tested). NEVER stops the launch."""
    try:
        import importlib.util

        spec = importlib.util.spec_from_file_location("paytience_ta_updater", BACKEND / "app" / "bias" / "ta_updater.py")
        if spec is None or spec.loader is None:
            raise ImportError("ta_updater.py not found")
        ta = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = ta
        spec.loader.exec_module(ta)
        say("Checking TradingAgents (the AI daily bias)…")
        branch, ref = ta.read_track_config(ROOT / "config" / "rules" / "lucid_flex_25k.yaml")
        st = ta.update(ROOT / ".venv-ta", ROOT / "vendor" / "TradingAgents", branch=branch, reference_version=ref)
        if st.get("last_error"):
            print("  ⚠ TradingAgents not updated (the app still starts; the Connections page shows this error).")
    except Exception as e:  # noqa: BLE001 - never block the launch
        print(f"  ⚠ TradingAgents check failed ({type(e).__name__}: {e}). The app still starts.")


def need(tool: str, url: str) -> str:
    path = shutil.which(tool)
    if not path:
        sys.exit(f"✗ {tool} is not installed. Install it from {url} and run this again.")
    return path


def main() -> None:
    if sys.version_info < (3, 11):
        sys.exit("✗ Python 3.11 or newer is needed: https://www.python.org/downloads/")
    npm = need("npm", "https://nodejs.org (LTS)")

    if not VPY.exists():
        say("Installing the app (first run only, a few minutes)…")
        run([sys.executable, "-m", "venv", ".venv"])
        run([str(VPY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        run([str(VPY), "-m", "pip", "install", "-q", "-e", "backend"])

    if not (FRONTEND / "node_modules").exists():
        say("Installing the dashboard…")
        run([npm, "ci", "--no-audit", "--no-fund"], cwd=FRONTEND)
    dist = FRONTEND / "dist" / "index.html"
    newest_src = max((p.stat().st_mtime for p in (FRONTEND / "src").rglob("*") if p.is_file()), default=0)
    if not dist.exists() or dist.stat().st_mtime < newest_src:
        say("Building the dashboard…")
        run([npm, "run", "build"], cwd=FRONTEND)

    env_file = ROOT / ".env"
    if not env_file.exists():
        say("Creating your secret keys (.env — keep this file private, never share it)…")
        keys = subprocess.run([str(VPY), "-m", "app.cli", "keys"], cwd=BACKEND, check=True, capture_output=True,
                              text=True).stdout
        example = (ROOT / ".env.example").read_text(encoding="utf-8")
        lines = [ln for ln in example.splitlines() if not ln.startswith(("PAYTIENCE_MASTER_KEY=", "PAYTIENCE_WEBHOOK_SECRET="))]
        env_file.write_text("\n".join(lines) + "\n" + keys, encoding="utf-8")

    (ROOT / "data").mkdir(exist_ok=True)
    say("Updating the database…")
    run([str(VPY), "-m", "alembic", "upgrade", "head"], cwd=BACKEND, stdout=subprocess.DEVNULL)

    has_user = subprocess.run(
        [str(VPY), "-c", "from app.db import make_engine; from app.settings import get_settings; from app.models import User;"
         "from sqlalchemy.orm import Session; e=make_engine(get_settings().database_url);"
         "s=Session(e); print(s.query(User).count())"],
        cwd=BACKEND, capture_output=True, text=True,
    ).stdout.strip()
    if has_user in ("", "0"):
        say(f"Create your dashboard login (user name: {USERNAME}). Choose a strong password:")
        run([str(VPY), "-m", "app.cli", "create-admin", USERNAME], cwd=BACKEND)

    import threading

    # D234: in the background - the server must be up for the 06:40 pre-flight even when a new commit needs minutes of pip
    threading.Thread(target=install_tradingagents, name="ta-update", daemon=True).start()

    host = "127.0.0.1"
    if "--phone" in sys.argv:  # same Wi-Fi only; the dashboard still needs your login
        import socket

        host = "0.0.0.0"
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
                sk.connect(("192.0.2.1", 80))  # no packet is sent; picks the Wi-Fi address
                lan = sk.getsockname()[0]
        except OSError:
            lan = "<this computer's IP>"
        say(f"PHONE: on the same Wi-Fi open http://{lan}:8000 → sign in → Share/⋮ menu → 'Add to Home Screen'.")
        print("  Only use this on your own home Wi-Fi. Away from home use a Cloudflare Tunnel (README).")
    if not VT_PY.exists():
        say("Installing Vibe-Trading (second AI opinion)…")
        try:
            run([sys.executable, "-m", "venv", ".venv-vt"])
            run([str(VT_PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
            run([str(VT_PY), "-m", "pip", "install", "-q", VT_PIN])
        except subprocess.CalledProcessError:
            print("  ⚠ Vibe-Trading install failed — the app still runs with TradingAgents alone. Re-run start later.")
            shutil.rmtree(ROOT / ".venv-vt", ignore_errors=True)

    say(f"Starting Paytience on {URL}  (PAPER mode by default — press Ctrl+C to stop)")
    if "--no-browser" not in sys.argv:
        def open_when_ready() -> None:
            for _ in range(120):
                try:
                    urllib.request.urlopen(URL + "/api/health", timeout=1)
                    try:  # owner preference: Chrome, then DuckDuckGo, else the system default
                        import importlib.util

                        spec = importlib.util.spec_from_file_location("paytience_browser", BACKEND / "app" / "browser_launch.py")
                        mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
                        spec.loader.exec_module(mod)  # type: ignore[union-attr]
                        mod.open_url(URL)
                    except Exception:  # noqa: BLE001 - never stop the launch over a browser
                        webbrowser.open(URL)
                    return
                except Exception:  # noqa: BLE001 - server still starting
                    time.sleep(1)
        threading.Thread(target=open_when_ready, daemon=True).start()
    try:  # the server's own exit (Ctrl+C / closed window) is not a setup failure
        subprocess.run([str(VPY), "-m", "uvicorn", "app.main:create_app", "--factory", "--host", host,
                        "--port", "8000"], cwd=BACKEND)
    except KeyboardInterrupt:
        pass
    print("\nPaytience stopped. Run start again any time.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"✗ A setup step failed ({' '.join(map(str, e.cmd))[:120]}). Fix the message above and run again.")
