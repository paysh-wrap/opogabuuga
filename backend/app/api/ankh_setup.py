"""D238: one-tap install + self-test of the AnkhReflect NinjaTrader add-on on THIS PC (developer-only).

Gated by the developer lock (valid X-Dev-Token, D195/D201) + login + CSRF. Runs the installer script
addon/AnkhReflect/setup/Install-AnkhReflect.ps1 once in the background. The pairing secret reaches the script ONLY
through the ANKH_SECRET environment variable (never the command line), is never returned or logged, and is redacted
from every stored output line. The script talks to localhost only; its self-test is Sim-only. No live gate changes.
"""

from __future__ import annotations

import secrets
import string
import subprocess
import sys
import tempfile
import threading
from collections import deque
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.api.dev import ankh_unlocked
from app.bias.ta_updater import scrubbed_env
from app.brand import BRAND

router = APIRouter(prefix="/api/dev/ankhreflect")

SCRIPT_NAME = "Install-AnkhReflect.ps1"
TIME_LIMIT_S = 20 * 60
MAX_LINES = 200
SECRET_ENV = "ANKH_SECRET"  # noqa: S105 — the variable NAME, not a secret
# Interpreter prefix; tests replace it to run a fake contract script on Linux.
INTERPRETER: list[str] = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
_STEP_STATES = ("PASS", "FAIL", "INFO", "WAIT")


def is_windows() -> bool:
    return sys.platform == "win32"


def addon_dir() -> Path | None:
    """addon/AnkhReflect in the source checkout or the frozen desktop bundle (_MEIPASS), if the script is there."""
    roots: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        roots.append(Path(meipass))
    roots.append(Path(__file__).resolve().parents[3])
    for r in roots:
        d = r / "addon" / "AnkhReflect"
        if (d / "setup" / SCRIPT_NAME).is_file():
            return d
    return None


def _new_secret() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(48))


class SetupRun:
    """State of the (single) background run. Thread-safe snapshot via status()."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.state = "idle"
        self.steps: list[dict[str, str]] = []
        self.lines: deque[str] = deque(maxlen=MAX_LINES)
        self.result = ""
        self.started_at: str | None = None
        self.finished_at: str | None = None
        self.proc: subprocess.Popen[str] | None = None
        self.cancelled = False

    def status(self) -> dict[str, Any]:
        with self.lock:
            return {
                "state": self.state,
                "steps": [dict(s) for s in self.steps],
                "last_lines": list(self.lines),
                "result": self.result,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
            }

    def add_line(self, raw: str, secret: str) -> None:
        line = raw.rstrip("\r\n").replace(secret, "••••") if secret else raw.rstrip("\r\n")
        parts = line.split(" ", 4)
        with self.lock:
            self.lines.append(line)
            if len(parts) >= 4 and parts[0] == "STEP" and parts[3] in _STEP_STATES:
                step = {
                    "n": parts[1],
                    "name": parts[2],
                    "state": parts[3],
                    "message": parts[4] if len(parts) > 4 else "",
                }
                for s in self.steps:  # a WAIT step later reports PASS/FAIL under the same number
                    if s["n"] == step["n"]:
                        s.update(step)
                        break
                else:
                    self.steps.append(step)
            elif len(parts) >= 2 and parts[0] == "RESULT" and parts[1] in ("PASS", "FAIL"):
                self.result = line.split(" ", 2)[2] if len(parts) > 2 else parts[1]


def _run(app: Any, run: SetupRun, cmd: list[str], env: dict[str, str], secret: str, actor: str) -> None:
    timed_out = threading.Event()
    code: int | None = None
    try:
        proc = subprocess.Popen(  # noqa: S603 — fixed interpreter + our own bundled script, no shell
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            # Never inherit the app's cwd (inside _internal): NinjaTrader started by the script would keep _internal
            # locked and every app update would fail and roll back (2026-12-15).
            cwd=tempfile.gettempdir(),
        )
        with run.lock:
            run.proc = proc
            cancel_now = run.cancelled
        if cancel_now:  # Cancel arrived before the process existed
            proc.kill()

        def _kill() -> None:
            timed_out.set()
            proc.kill()

        timer = threading.Timer(TIME_LIMIT_S, _kill)
        timer.daemon = True
        timer.start()
        try:
            assert proc.stdout is not None
            for raw in proc.stdout:
                run.add_line(raw, secret)
            code = proc.wait()
        finally:
            timer.cancel()
    except OSError as e:
        run.add_line(f"cannot start PowerShell ({type(e).__name__})", secret)
    with run.lock:
        run.proc = None
        if run.cancelled:
            run.state, run.result = "fail", "cancelled — click Install & test to try again"
        elif timed_out.is_set():
            run.state, run.result = "fail", f"stopped: took longer than {TIME_LIMIT_S // 60} minutes"
        elif code == 0:
            run.state = "pass"
            run.result = run.result or "AnkhReflect installed and self-test passed"
        else:
            run.state = "fail"
            if code == 2:
                run.result = run.result or "NinjaTrader 8 not found — install it and start it once, then try again"
            else:
                run.result = run.result or f"setup failed (exit {code})"
        run.finished_at = app.state.clock.now().isoformat()
        state, exit_code = run.state, code
    try:
        with app.state.sessionmaker() as s:
            audit.record(
                s, app.state.clock, actor, "dev.ankh_setup_done", "ankhreflect", {"state": state, "exit": exit_code}
            )
            s.commit()
    except Exception:  # noqa: S110 — audit failure must not leave the run stuck "running"
        pass


def _run_state(app: Any) -> SetupRun:
    if not hasattr(app.state, "ankh_setup"):
        app.state.ankh_setup = SetupRun()
    return app.state.ankh_setup  # type: ignore[no-any-return]


async def _ensure_secret(request: Request, db: Session, actor: str) -> str:
    from app.connections import service as conn
    from app.crypto import MasterKeyMissing, Vault
    from app.models import ApiCredential

    st = request.app.state
    try:
        vault = Vault(st.settings.master_key.get_secret_value())
    except MasterKeyMissing as e:
        raise HTTPException(400, "master key missing — run `make keys` first") from e
    row = db.execute(select(ApiCredential).where(ApiCredential.provider == "ankhreflect")).scalar_one_or_none()
    if row is not None:
        tok = vault.open(row.ciphertext).get("token", "")
        if len(tok) >= 32:
            return tok
    elif db.execute(select(ApiCredential).where(ApiCredential.provider == "crosstrade")).scalar_one_or_none():
        raise HTTPException(400, "CrossTrade is saved — remove it first (only ONE bridge may be saved, D194)")
    tok = _new_secret()
    await conn.save_and_test(db, vault, st.clock, st.http, st.ta, "ankhreflect", {"token": tok}, actor)
    db.commit()
    return tok


@router.post("/setup")
async def start_setup(
    request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    run = _run_state(request.app)
    with run.lock:
        if run.state == "running":
            raise HTTPException(409, "the AnkhReflect setup is already running")
    if not is_windows():
        raise HTTPException(400, "the one-tap setup only runs on the Windows PC where NinjaTrader 8 is installed")
    d = addon_dir()
    if d is None:
        raise HTTPException(400, f"the add-on setup files ({SCRIPT_NAME}) were not found in this {BRAND} copy")
    secret = await _ensure_secret(request, db, p.user.username)
    server = request.scope.get("server") or ("127.0.0.1", 8000)
    port = int(server[1] or 8000)
    cmd = [*INTERPRETER, str(d / "setup" / SCRIPT_NAME), "-NonInteractive"]
    cmd += ["-ServerUrl", f"ws://127.0.0.1:{port}/api/ankh/ws", "-SecretFromEnv", SECRET_ENV]
    env = scrubbed_env(extra={SECRET_ENV: secret})
    with run.lock:
        if run.state == "running":
            raise HTTPException(409, "the AnkhReflect setup is already running")
        run.state, run.result = "running", ""
        run.steps, run.lines = [], deque(maxlen=MAX_LINES)
        run.proc, run.cancelled = None, False
        run.started_at, run.finished_at = request.app.state.clock.now().isoformat(), None
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankh_setup_started", "ankhreflect", {"port": port})
    db.commit()
    threading.Thread(
        target=_run, args=(request.app, run, cmd, env, secret, p.user.username), daemon=True, name="ankh-setup"
    ).start()
    return {"started": True}


@router.post("/setup/cancel")
def cancel_setup(
    request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Stop a running install so it can be started again without restarting Paytience. Ends ONLY the installer
    process, never NinjaTrader (which the installer starts as a separate process); the Sim-only self-test inside
    NinjaTrader is not touched."""
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    run = _run_state(request.app)
    with run.lock:
        if run.state != "running":
            return {"cancelled": False}
        run.cancelled = True
        proc = run.proc
    if proc is not None:
        try:
            proc.kill()  # the reader thread then sees EOF and marks the run "fail: cancelled"
        except OSError:
            pass
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankh_setup_cancelled", "ankhreflect")
    db.commit()
    return {"cancelled": True}


@router.get("/setup/status")
def setup_status(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    return _run_state(request.app).status()


@router.post("/setup/secret")
def setup_secret(
    request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """D238 (owner 2026-12-14): copy the pairing secret after a FINISHED run (dev token + login + CSRF; audited)."""
    from app.crypto import MasterKeyMissing, Vault
    from app.models import ApiCredential

    if not ankh_unlocked(db):
        raise HTTPException(403, "unlock the developer options first")
    if _run_state(request.app).status()["state"] not in ("pass", "fail"):
        raise HTTPException(409, "run Install & test first and wait until it finishes")
    row = db.execute(select(ApiCredential).where(ApiCredential.provider == "ankhreflect")).scalar_one_or_none()
    try:
        tok = (
            Vault(request.app.state.settings.master_key.get_secret_value()).open(row.ciphertext).get("token", "")
            if row
            else ""
        )
    except MasterKeyMissing as e:
        raise HTTPException(400, "master key missing") from e
    if not tok:
        raise HTTPException(404, "no pairing secret is saved")
    audit.record(db, request.app.state.clock, p.user.username, "dev.ankh_secret_copied", "ankhreflect")
    db.commit()
    return {"secret": tok}
