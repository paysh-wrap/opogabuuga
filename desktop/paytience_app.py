"""Paytience desktop entry point (packaged with PyInstaller into Paytience.exe / Paytience.app).

Nothing to install: Python, the backend and the built dashboard are inside the executable. On first run it creates
your keys (.env), the database and your login, then opens the dashboard in your browser. TradingAgents and
Vibe-Trading are downloaded into their own folders on first run (internet needed once); until then the bias is
NO_TRADE and nothing trades.
All user data lives next to the executable in ./paytience-data (keys, database, logs)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
BUNDLE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))  # repo root when not frozen
EXE_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parents[1]
DATA = EXE_DIR / "paytience-data"
URL = "http://127.0.0.1:8000"  # health checks (always loopback)


def ui_url() -> str:
    """D103: every build opens under its OWN browser origin (paytience-<commit7>.localhost). *.localhost always resolves to this
    PC, but the browser treats each name as a different site, so an old build's cached page / service worker can never
    serve a blank or stale interface for a new build. Dev builds keep 127.0.0.1."""
    try:
        from app.updater import load_version

        v = load_version()
        if v.commit and v.commit != "dev":
            stamp = "".join(ch for ch in v.built_at if ch.isdigit())[:12]  # rebuilds of one commit get a new name too
            return f"http://paytience-{v.commit[:7]}{'-' + stamp if stamp else ''}.localhost:8000"
    except Exception:  # noqa: BLE001 - never block startup on a name
        return URL
    return URL
USERNAME = "PayDay"
# D234: TradingAgents = the tip of branch bias.track_branch (0.7.x, Python line) at every launch - no fixed pin.
VT_PIN = "vibe-trading-ai[anthropic]==0.1.19"
WIN = os.name == "nt"


def say(msg: str) -> None:
    print(f"\n▶ {msg}", flush=True)


def _keystore():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import keystore

    return keystore


def _atomic_write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _read_env_lines(env_file: Path) -> list[str]:
    return env_file.read_text(encoding="utf-8").splitlines() if env_file.exists() else []


def _env_value(lines: list[str], name: str) -> str | None:
    for line in lines:
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if k.strip() == name:
                return v.strip()
    return None


def apply_keystore(env_file: Path, ks=None, is_windows: bool | None = None) -> None:
    """Audit #6 (opt-in, PAYTIENCE_KEYSTORE=dpapi): keep the master key in a Windows DPAPI blob instead of plain text.
    Unset / any other value / non-Windows = no change at all. Never logs the key. If the blob cannot be unlocked the app
    stops (a new key would orphan every saved token)."""
    if not (WIN if is_windows is None else is_windows):
        return
    lines = _read_env_lines(env_file)
    from_env = os.environ.get("PAYTIENCE_KEYSTORE")
    setting = (from_env if from_env is not None else _env_value(lines, "PAYTIENCE_KEYSTORE") or "").strip().lower()
    if setting != "dpapi":
        return
    ks = ks or _keystore()
    blob_file = DATA / "master.key.dpapi"
    plain = _env_value(lines, "PAYTIENCE_MASTER_KEY")
    if not plain:
        if not blob_file.exists():
            return  # nothing to migrate and nothing stored
        try:
            os.environ["PAYTIENCE_MASTER_KEY"] = ks.unprotect(blob_file.read_bytes()).decode("utf-8")
        except Exception:  # noqa: BLE001 - fail closed, never create a new key
            msg = (
                "The Paytience master key could not be unlocked for this Windows user. It is tied to the Windows account "
                "that enabled PAYTIENCE_KEYSTORE=dpapi. Sign in as that user, or restore the key from your offline .env "
                "backup (see docs/DEPLOY.md). Paytience will not start without it."
            )
            print(f"\n✗ {msg}", flush=True)
            if WIN:
                try:
                    import ctypes

                    ctypes.windll.user32.MessageBoxW(0, msg, "Sabali's P.F", 0x10)  # type: ignore[attr-defined]
                except Exception as e:  # noqa: BLE001 - the printed message is enough
                    print(f"  (message box unavailable: {type(e).__name__})", flush=True)
            sys.exit(3)
        return
    try:  # migrate (or finish an interrupted migration): the plaintext key wins
        key = plain.encode("utf-8")
        if ks.unprotect(ks.protect(key)) != key:
            raise ValueError("round trip mismatch")
        _atomic_write(blob_file, ks.protect(key))
        if ks.unprotect(blob_file.read_bytes()) != key:
            raise ValueError("read-back mismatch")
        kept = [ln for ln in lines if not (not ln.startswith("#") and ln.split("=", 1)[0].strip() == "PAYTIENCE_MASTER_KEY")]
        if from_env is not None and _env_value(lines, "PAYTIENCE_KEYSTORE") is None:
            kept.append("PAYTIENCE_KEYSTORE=dpapi")
        _atomic_write(env_file, ("\n".join(kept) + "\n").encode("utf-8"))
        os.environ["PAYTIENCE_MASTER_KEY"] = plain
        say("Master key moved to the Windows DPAPI store (paytience-data/master.key.dpapi).")
    except Exception as e:  # noqa: BLE001 - keep .env untouched, continue as today
        print(f"  note: DPAPI migration skipped ({type(e).__name__}); .env left unchanged")


def ensure_env() -> None:
    DATA.mkdir(exist_ok=True)
    env_file = DATA / ".env"
    if not env_file.exists():
        say("Creating your secret keys (paytience-data/.env — keep this folder private)…")
        from app.crypto import new_master_key

        keep_blob = (
            os.environ.get("PAYTIENCE_KEYSTORE", "").strip().lower() == "dpapi" and (DATA / "master.key.dpapi").exists()
        )  # a stored key exists: never create a new one
        key_line = "" if keep_blob else f"PAYTIENCE_MASTER_KEY={new_master_key()}\n"
        env_file.write_text(
            f"{key_line}PAYTIENCE_WEBHOOK_SECRET={secrets.token_urlsafe(32)}\nPAYTIENCE_COOKIE_SECURE=false\n",
            encoding="utf-8",
        )
    restrict_env_acl(env_file)
    apply_keystore(env_file)
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())
    os.environ["PAYTIENCE_DATABASE_URL"] = f"sqlite:///{(DATA / 'paytience.db').as_posix()}"
    os.environ["PAYTIENCE_WEB_DIST"] = str(BUNDLE / "frontend" / "dist")
    os.environ["PAYTIENCE_RULES_PATH"] = str(BUNDLE / "config" / "rules" / "lucid_flex_25k.yaml")
    os.environ["PAYTIENCE_TA_PYTHON"] = str(DATA / ".venv-ta" / ("Scripts/python.exe" if WIN else "bin/python"))
    os.environ["PAYTIENCE_VT_ROOT"] = str(DATA)
    os.environ["PAYTIENCE_TR1_ROOT"] = str(DATA)  # D94: optional .venv-tr1 + TR1_HOME under paytience-data
    os.environ["PAYTIENCE_TOOLS_DIR"] = str(DATA / "tools")  # D79: ngrok / cloudflared live in their own folder
    os.environ["PAYTIENCE_VERSION_FILE"] = str(BUNDLE / "desktop" / "version.json")  # D88: commit + build time
    if FROZEN:  # D88: auto-update only for the packaged app; paytience-data is never touched by an update
        os.environ["PAYTIENCE_APP_DIR"] = str(EXE_DIR)
        os.environ["PAYTIENCE_UPDATES_DIR"] = str(DATA / "updates")
        (DATA / "updates").mkdir(exist_ok=True)
    os.environ["PAYTIENCE_TUNNEL_AUTOSTART"] = "true"  # ngrok static domain if saved, else Cloudflare quick tunnel + warning


def restrict_env_acl(env_file: Path, run=subprocess.run, is_windows: bool | None = None) -> bool:
    """Audit #6 (minimum): on Windows only, restrict paytience-data/.env to the current user (icacls). Best effort:
    any failure is logged and ignored, startup never fails. Non-Windows does nothing. The key is not moved or re-read.
    Two steps so a failed grant can never leave the file unreadable: grant the user first; only if that worked remove
    the inherited entries; then check the file still reads, else reset its permissions to the inherited defaults."""
    if not (WIN if is_windows is None else is_windows):
        return False
    try:
        user = os.environ.get("USERNAME", "")
        if not user:
            return False
        dom = os.environ.get("USERDOMAIN", "")
        who = f"{dom}\\{user}" if dom else user

        def icacls(*args: str) -> int:
            return run(["icacls", str(env_file), *args], capture_output=True, text=True, check=False, timeout=15).returncode

        if icacls("/grant:r", f"{who}:F"):
            print("  note: could not restrict .env permissions (grant failed); continuing")
            return False
        if icacls("/inheritance:r"):
            print("  note: could not restrict .env permissions (inheritance kept); continuing")
            return False
        try:
            env_file.read_bytes()
        except OSError:
            icacls("/reset")  # never leave the app unable to read its own key
            print("  note: .env permissions reset (the file was not readable after restricting); continuing")
            return False
        return True
    except Exception as e:  # noqa: BLE001 - never block startup
        print(f"  note: could not restrict .env permissions ({type(e).__name__}); continuing")
        return False


def bind_host() -> str:
    """Audit #4 (opt-in): PAYTIENCE_BIND=local binds 127.0.0.1; unset or anything else = 0.0.0.0 (phone/LAN access, as today)."""
    return "127.0.0.1" if os.environ.get("PAYTIENCE_BIND", "").strip().lower() == "local" else "0.0.0.0"


def uvicorn_kwargs(host: str) -> dict:
    """Audit #7: behind a tunnel every visitor is 127.0.0.1, so trust X-Forwarded-For ONLY from loopback (the tunnel
    client). A direct LAN client is not in the allow-list, so it cannot spoof its address."""
    return {"host": host, "port": PORT, "log_level": "warning", "proxy_headers": True, "forwarded_allow_ips": "127.0.0.1"}


def migrate() -> None:
    say("Updating the database…")
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BUNDLE / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(BUNDLE / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", os.environ["PAYTIENCE_DATABASE_URL"])
    command.upgrade(cfg, "head")


def ensure_login() -> None:
    from sqlalchemy.orm import Session

    from app.auth import create_user
    from app.db import make_engine
    from app.models import User

    with Session(make_engine(os.environ["PAYTIENCE_DATABASE_URL"])) as s:
        reset = DATA / "reset-password.txt"
        existing = s.query(User).filter(User.username == USERNAME).one_or_none()
        if existing is not None and not reset.exists():
            return
        if existing is not None:  # forgot password: drop a file named reset-password.txt in paytience-data
            say("Password reset requested — choose a NEW password for PayDay.")
        if existing is None:
            say(f"Create your dashboard login (user name: {USERNAME}). Choose a strong password.")
        import getpass

        pw = os.environ.pop("PAYTIENCE_ADMIN_PASSWORD", "")  # automated setups/tests; otherwise ask
        while not pw:
            pw = getpass.getpass("Password: ")
            if len(pw) < 12 or pw != getpass.getpass("Repeat password: "):  # auth.hash_password needs 12
                print("  Passwords must match and be at least 12 characters.")
                pw = ""
        if existing is not None:
            from app.auth import hash_password

            existing.password_hash = hash_password(pw)
            reset.unlink(missing_ok=True)
        else:
            create_user(s, USERNAME, pw)
        s.commit()


def _run(cmd: list[str]) -> None:
    """Run a helper command with a clean environment (the frozen app's PYTHON* vars break child Pythons) and
    surface its real error text instead of a bare CalledProcessError."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "VIRTUAL_ENV", "_MEI", "PIP_"))}
    # D119: cwd=paytience-data — the app's cwd is inside _internal, and a long uv/pip child inheriting it kept
    # _internal locked so an update could not swap it
    r = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(DATA), check=False)
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:4])}… exit {r.returncode}: {(r.stderr or r.stdout).strip()[-600:]}")


def _python_for_venv() -> list[str]:
    """A real Python to build helper venvs with: the system one if present, else uv (downloads one)."""
    uv = DATA / ("uv.exe" if WIN else "uv")
    if not uv.exists():
        say("Fetching a private Python runtime (one time)…")
        if WIN:  # plain download of uv.exe (no PowerShell: blocked/odd paths made that fail)
            import io
            import zipfile
            DATA.mkdir(parents=True, exist_ok=True)
            url = "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip"
            with urllib.request.urlopen(url, timeout=180) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            uv.write_bytes(z.read("uv.exe"))
        else:
            _run(["sh", "-c", f"curl -LsSf https://astral.sh/uv/install.sh | UV_INSTALL_DIR='{DATA}' sh"])
    return [str(uv)]  # uv creates the venvs and installs into them


def update_tradingagents() -> None:
    """D234: newest TradingAgents of the Python line. Never raises (the app starts regardless)."""
    try:
        from app.bias import ta_updater as ta

        py = _python_for_venv()
        use_uv = py[0].endswith(("uv", "uv.exe"))
        rules = BUNDLE / "config" / "rules" / "lucid_flex_25k.yaml"
        branch, ref = ta.read_track_config(rules)

        def venv_cmd(path: Path) -> list[str]:
            return [py[0], "venv", "--python", "3.12", str(path)] if use_uv else [*py, "-m", "venv", str(path)]

        def pip_cmd(vpy: Path, src: Path) -> list[str]:
            if use_uv:
                return [py[0], "pip", "install", "--python", str(vpy), "-q", str(src)]
            return [str(vpy), "-m", "pip", "install", "-q", str(src)]

        def runner(cmd: list[str], env: dict[str, str], _cwd: Path | None, timeout: float) -> tuple[int, str]:
            # cwd = paytience-data (D119: the app's own cwd is inside _internal and must not stay locked)
            return ta._default_runner(cmd, env, DATA, timeout)  # noqa: SLF001

        if not (DATA / ".venv-ta" / ".paytience_ta_commit").exists():
            say("Installing TradingAgents (the AI daily bias) — a few minutes...")
        st = ta.update(
            DATA / ".venv-ta", DATA / "TradingAgents-src", branch=branch, reference_version=ref,
            runner=runner, venv_cmd=venv_cmd, pip_cmd=pip_cmd, win=WIN,
        )  # fmt: skip
        if st.get("last_error"):
            print("  ⚠ TradingAgents not updated; the app keeps running (the Connections page shows the error).")
    except Exception as e:  # noqa: BLE001 - optional tool; the app still runs
        print(f"  ⚠ TradingAgents check failed ({type(e).__name__}: {e}). The app still runs.")


def ensure_ai_tools() -> None:
    """TradingAgents (D234: tip of the 0.7.x branch at every launch, staged + smoke-tested, git optional) + Vibe-Trading
    (pinned), each in its own venv under paytience-data. Failures never stop the app: the previous TradingAgents stays
    (or the bias is NO_TRADE until one installs) and the error is shown in the app."""
    import shutil

    update_tradingagents()  # D234: before Vibe-Trading; never raises
    vt_exe = DATA / ".venv-vt" / ("Scripts/vibe-trading.exe" if WIN else "bin/vibe-trading")
    vt_py = DATA / ".venv-vt" / ("Scripts/python.exe" if WIN else "bin/python")

    def ready(venv_dir: Path, py: Path, probe: str) -> bool:
        """D104: a tool counts as installed only if its marker exists (written after a SUCCESSFUL install) or, for a venv
        made by an older build, a real import works. A venv that merely has python.exe (install killed half-way) is NOT ready."""
        marker = venv_dir / ".paytience-ok"
        if marker.exists():
            return True
        if not py.exists():
            return False
        try:
            _run([str(py), "-c", probe])
        except Exception:  # noqa: BLE001 - broken/half-built → reinstall
            return False
        marker.write_text("ok", encoding="utf-8")
        return True

    vt_ok = ready(DATA / ".venv-vt", vt_py, "import importlib.metadata as m; m.version('vibe-trading-ai')")
    try:
        py = _python_for_venv()
        use_uv = py[0].endswith(("uv", "uv.exe"))

        def venv(path: Path) -> None:
            if use_uv:
                _run([py[0], "venv", "--python", "3.12", str(path)])
            else:
                _run([*py, "-m", "venv", str(path)])

        def pip(path: Path, *args: str) -> None:
            vpy = path / ("Scripts/python.exe" if WIN else "bin/python")
            if use_uv:
                _run([py[0], "pip", "install", "--python", str(vpy), "-q", *args])
            else:
                _run([str(vpy), "-m", "pip", "install", "-q", *args])

        if not vt_ok:
            say("Installing Vibe-Trading (second AI opinion)…")
            shutil.rmtree(DATA / ".venv-vt", ignore_errors=True)
            try:
                venv(DATA / ".venv-vt")
                pip(DATA / ".venv-vt", VT_PIN)
                (DATA / ".venv-vt" / ".paytience-ok").write_text("ok", encoding="utf-8")
                say("Vibe-Trading installed.")
            except Exception:
                shutil.rmtree(DATA / ".venv-vt", ignore_errors=True)
                raise
    except Exception as e:  # noqa: BLE001 - optional tools; the app still runs
        print(f"  ⚠ AI tools not installed yet ({type(e).__name__}: {e}). The app runs; no trades until they install. "
              "It retries every time Paytience starts (needs internet).")


PORT = 8000
RUN_DIR = DATA / "run"
TOKEN_FILE = RUN_DIR / "shutdown.token"


def free_port_or_exit() -> None:
    """D97: never let an OLD Paytience keep serving :8000 (stale UI/server). Retire a verified old Paytience, else stop."""
    from app.portguard import PortBusy, ensure_port_free

    try:
        ensure_port_free(PORT, TOKEN_FILE, say=say)
    except PortBusy as e:
        msg = str(e)
        print(f"\n✗ {msg}", flush=True)
        if WIN:  # the console may be hidden/closing: also show a window
            try:
                import ctypes

                ctypes.windll.user32.MessageBoxW(0, msg, "Sabali's P.F", 0x10)  # type: ignore[attr-defined]
            except Exception:  # noqa: BLE001 - the printed message is enough
                pass
        sys.exit(2)


def publish_shutdown_token() -> None:
    """Per-process secret that lets a NEWER Paytience ask this one to exit (local-only endpoint). Written only after
    the port guard ran, so we never overwrite the token of the process we are about to retire."""
    from app.buildinfo import SHUTDOWN_TOKEN_ENV

    token = secrets.token_urlsafe(32)
    os.environ[SHUTDOWN_TOKEN_ENV] = token
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(token, encoding="utf-8")


def serve(host: str) -> None:
    import uvicorn

    from app.main import create_app

    say(f"Sabali's P.F is running — open {ui_url()}  (PAPER mode — close this window to stop)")
    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, **uvicorn_kwargs(host)))
    app.state.request_shutdown = lambda: setattr(server, "should_exit", True)  # graceful exit for /api/system/shutdown
    try:
        server.run()
    except SystemExit:  # uvicorn exits with 1 when it cannot bind: say so instead of a vanishing window
        print(f"\n✗ Paytience could not open port {PORT}. Close the program using it and start Paytience again.", flush=True)
        raise
    finally:
        TOKEN_FILE.unlink(missing_ok=True)


RESTART_NOTE_ENV = "PAYTIENCE_RESTART_NOTE"  # read once by the new server's startup → error notification (+ Discord)


def supervise(run_once, *, max_restarts: int = 5, window_s: float = 600.0, backoff=(2, 5, 15, 30, 60),
              sleep=time.sleep, monotonic=time.monotonic) -> int:
    """Restart watchdog: run the server again after an unexpected crash (an exception out of serve). A clean exit
    (window closed, /api/system/shutdown, port in use = SystemExit, Ctrl+C) is never restarted. Capped: more than
    `max_restarts` crashes inside `window_s` → give up and say so. Each restart is a FRESH create_app(), so the
    app comes back exactly as on a fresh start: PAPER, paused/disarmed; nothing is auto-armed or resumed."""
    crashes: list[float] = []
    while True:
        try:
            run_once()
            return len(crashes)
        except (SystemExit, KeyboardInterrupt):
            raise
        except Exception as e:  # noqa: BLE001 - the crash we supervise
            now = monotonic()
            crashes = [c for c in crashes if now - c < window_s] + [now]
            if len(crashes) > max_restarts:
                print(f"\n✗ Paytience crashed {len(crashes)} times in {int(window_s)} s — not restarting again.",
                      flush=True)
                raise
            wait = backoff[min(len(crashes) - 1, len(backoff) - 1)]
            print(f"\n⚠ Paytience server crashed ({type(e).__name__}); restarting in {wait} s "
                  f"(restart {len(crashes)}/{max_restarts}, comes back PAUSED).", flush=True)
            os.environ[RESTART_NOTE_ENV] = f"restart {len(crashes)}/{max_restarts} after {type(e).__name__}"
            sleep(wait)
            publish_shutdown_token()


def main() -> None:
    sys.path.insert(0, str(BUNDLE / "backend"))
    os.chdir(BUNDLE / "backend")
    ensure_env()
    free_port_or_exit()  # before the DB is touched and before uvicorn binds
    publish_shutdown_token()
    migrate()
    ensure_login()
    # D104: install the AI tools in the background so the dashboard opens at once (retried on every start).
    threading.Thread(target=ensure_ai_tools, name="ai-tools", daemon=True).start()
    # Always reachable from your own devices (phone app on the same Wi-Fi or via Tailscale); login still required.
    host = bind_host()
    addrs = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            addrs.add(info[4][0])
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("192.0.2.1", 80))
            addrs.add(sk.getsockname()[0])
    except OSError:
        pass
    ts = sorted(a for a in addrs if a.startswith("100."))  # Tailscale addresses are 100.x.x.x
    lan = sorted(a for a in addrs if not a.startswith(("127.", "100.")))
    if ts:
        say(f"PHONE (Tailscale, works on mobile data): http://{ts[0]}:8000")
    else:
        say("PHONE via Tailscale: Tailscale not detected on this computer — install it and sign in, then restart.")
    for a in lan:
        print(f"  PHONE (same Wi-Fi): http://{a}:8000")
    print("  If the phone can't connect: allow Paytience in the Windows firewall prompt (Private + Public).")

    def open_when_ready() -> None:
        for _ in range(120):
            try:
                with urllib.request.urlopen(URL + "/api/health", timeout=1) as r:
                    h = json.loads(r.read().decode("utf-8"))
                if h.get("pid") != os.getpid():  # D97: an OLD server answering is not "ready" — never open its UI
                    raise RuntimeError("health answered by another process")
                if FROZEN:  # D88: tell a pending update the new version started; drop backups (old-*)
                    from app.updater import on_healthy_start

                    try:
                        failed = on_healthy_start(DATA / "updates", str((h.get("build") or {}).get("commit", "")))
                        if failed:
                            print(f"  ⚠ {failed}")
                    except OSError as e:
                        print(f"  ⚠ Update bookkeeping failed: {e}")
                try:  # owner preference: Chrome, then DuckDuckGo, else the system default (Edge)
                    from app.browser_launch import open_url

                    open_url(ui_url())
                except Exception:  # noqa: BLE001 - never stop the launch over a browser
                    webbrowser.open(ui_url())
                return
            except Exception:  # noqa: BLE001 - still starting
                time.sleep(1)

    free_port_or_exit()  # again: the AI-tool install above can take minutes
    threading.Thread(target=open_when_ready, daemon=True).start()
    try:  # a sleeping PC drops the TradingView feed + the broker link: keep Windows awake while the app runs
        from app.keep_awake import start as keep_awake

        keep_awake()
    except Exception:  # noqa: BLE001 - never stop the launch over this
        pass
    supervise(lambda: serve(host))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as e:  # noqa: BLE001 - show the error instead of a vanishing window
        print(f"\n✗ Paytience could not start: {type(e).__name__}: {e}")
        input("Press Enter to close…")
