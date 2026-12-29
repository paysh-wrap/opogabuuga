"""D88: desktop auto-update API. Install only on user click; blocked while positions are open or automation armed."""

from __future__ import annotations

import asyncio
import os
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit, updater
from app.api.deps import Principal, current_user, get_db
from app.auth import CSRF_HEADER
from app.brand import BRAND
from app.connections import service as conn
from app.crypto import MasterKeyMissing, Vault
from app.models import Account

router = APIRouter(prefix="/api/updates")
log = structlog.get_logger()
PID = "github_updates"


def _desktop() -> tuple[Path, Path] | None:
    app_dir, updates = os.environ.get("PAYTIENCE_APP_DIR"), os.environ.get("PAYTIENCE_UPDATES_DIR")
    return (Path(app_dir), Path(updates)) if app_dir and updates else None


def _token(request: Request, db: Session) -> str | None:
    try:
        vault = Vault(request.app.state.settings.master_key.get_secret_value())
    except MasterKeyMissing:
        return None
    creds = conn.credentials(db, vault, PID)
    return (creds or {}).get("token") or None


async def _blocked(request: Request, db: Session) -> str | None:
    c = request.app.state.controller
    try:
        positions = len(await c.open_positions(db))
    except Exception:  # unknown broker state = not safe to update ...
        positions = 0
        tracked = {t.account for t in c.om.trades.values() if not t.closed}
        for a in db.execute(select(Account)).scalars():
            if a.broker_account_id not in c.adapter.accounts:
                continue
            try:
                positions += len(await c.adapter.get_positions(a.broker_account_id))
            except Exception as e:
                # D206: ... unless the account is disarmed and holds no trade of ours (e.g. a wrong / old account id
                # NinjaTrader does not show): an unreadable account we never traded cannot block the fix for it
                if a.armed or a.broker_account_id in tracked:
                    return f"Could not read positions of {a.label or a.id} ({type(e).__name__}) — update blocked"
    armed = db.execute(select(func.count()).select_from(Account).where(Account.armed)).scalar_one()
    return updater.block_reason(positions, int(armed), str(c.mode))


def _fail(request: Request, title: str, detail: str) -> None:
    log.error("update.failed", title=title, detail=detail)
    request.app.state.controller.notify("error", title, detail, "update")
    request.app.state.update_last = {**getattr(request.app.state, "update_last", {}), "error": detail}


def _log_tail(path: Path, n: int = 6) -> list[str]:
    """Last lines of update.log, so the update screen can show WHY an install rolled back (never secrets: the .bat
    only logs steps and file moves)."""
    try:
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    except OSError:
        return []
    return [ln[:300] for ln in lines[-n:]]


@router.get("")
async def status(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    d = _desktop()
    failed = None
    failed_log: list[str] = []
    if d and (d[1] / updater.FAILED_FLAG).exists():
        failed = (d[1] / updater.FAILED_FLAG).read_text(encoding="utf-8").strip()
        failed_log = _log_tail(d[1] / "update.log")
    return {
        "version": updater.load_version().as_dict(),
        "desktop": d is not None,
        "token_set": _token(request, db) is not None,
        "last_check": getattr(request.app.state, "update_last", None),
        "failed_update": failed,
        "failed_log": failed_log,
        "blocked": await _blocked(request, db),
    }


@router.post("/check")
async def check(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    try:
        res = await updater.check(request.app.state.http, _token(request, db), updater.load_version())
    except updater.UpdateError as e:
        _fail(request, "Update check failed", str(e))
        raise HTTPException(502, str(e)) from e
    res["checked_at"] = request.app.state.clock.now().isoformat()
    request.app.state.update_last = res
    log.info("update.checked", available=res["available"], commit=res.get("commit"))
    return res


@router.post("/dismiss-failure")
def dismiss(_: Principal = Depends(current_user)) -> dict[str, bool]:
    d = _desktop()
    if d:
        (d[1] / updater.FAILED_FLAG).unlink(missing_ok=True)
    return {"ok": True}


def _launch(script: Path) -> None:  # pragma: no cover - Windows only
    # CREATE_NO_WINDOW (not DETACHED_PROCESS): the script's tasklist/findstr/timeout share one hidden console
    # instead of each flashing a black window.
    # D119: cwd = the updates folder (the app's own cwd is inside _internal and would keep it locked), and break away
    # from any job object so TerminateProcess of this app 2 s later cannot take the script down with it.
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    breakaway = getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0x01000000)
    args = ["cmd", "/c", str(script)]
    try:
        subprocess.Popen(args, creationflags=flags | breakaway, close_fds=True, cwd=str(script.parent))  # noqa: S603
    except OSError:  # the job forbids breakaway: still start it (no job is the normal case)
        subprocess.Popen(args, creationflags=flags, close_fds=True, cwd=str(script.parent))  # noqa: S603
    asyncio.get_running_loop().call_later(2.0, _hard_exit)


def _hard_exit() -> None:  # pragma: no cover - Windows only
    """os._exit can hang on Windows (DLL detach under the loader lock); TerminateProcess cannot."""
    import ctypes

    k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    k32.TerminateProcess(k32.GetCurrentProcess(), 0)
    os._exit(0)


@router.post("/install")
async def install(
    request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return await _perform_install(request, db, p.user.username)


async def _perform_install(request: Request, db: Session, actor: str) -> dict[str, Any]:
    st = request.app.state
    d = _desktop()
    if d is None or (os.name != "nt" and not os.environ.get("PAYTIENCE_UPDATE_DRY_RUN")):
        raise HTTPException(409, "Installing updates only works in the Windows desktop app")
    app_dir, updates = d
    reason = await _blocked(request, db)
    if reason:
        raise HTTPException(409, reason)
    token = _token(request, db)
    if not token:
        raise HTTPException(409, "Add the GitHub (app updates) token on the Connections page first")
    try:
        res = await updater.check(st.http, token, updater.load_version())
        if not res["available"] or not res["asset"]:
            raise updater.UpdateError("No newer version available")
        log.info("update.download", commit=res["commit"], size=res["asset"].get("size"))
        zip_path = await updater.download(st.http, token, res["asset"], updates, res.get("sig_asset"))
        log.info("update.verified", sha256_checked=res["asset"].get("digest") is not None)
        new_dir = updater.extract(zip_path, updates / "staging")
        backup = updates / f"old-{int(time.time())}"
        script = updates / "apply-update.bat"
        expected = res["commit"] or ""
        (updates / updater.EXPECTED_FILE).write_text(expected, encoding="utf-8")  # D97: new app must run THIS commit
        script.write_text(
            updater.updater_script(app_dir, new_dir, backup, updates, os.getpid(), expected_commit=expected),
            encoding=updater.script_encoding(),
        )
        (updates / updater.FAILED_FLAG).unlink(missing_ok=True)
    except (updater.UpdateError, OSError) as e:
        (updates / updater.EXPECTED_FILE).unlink(missing_ok=True)  # B6: never leave a stale expected commit
        _fail(request, "Update failed — old version kept", str(e))
        raise HTTPException(502, str(e)) from e
    except Exception as e:  # D101: name the real cause, never a bare "internal error"
        log.exception("update.install_failed", error=type(e).__name__)
        msg = f"{type(e).__name__}: {str(e)[:200]}"
        (updates / updater.EXPECTED_FILE).unlink(missing_ok=True)  # B6
        _fail(request, "Update failed — old version kept", msg)
        raise HTTPException(502, f"Update failed — old version kept ({msg})") from e
    try:
        audit.record(db, st.clock, actor, "app.update_install", res["commit"] or "", {})
        db.commit()
        log.info("update.launching", script=str(script))
        if os.name == "nt":  # pragma: no cover
            _launch(script)
    except Exception as e:  # launch/audit failure must say why and leave the old version running
        log.exception("update.launch_failed", error=type(e).__name__)
        (updates / updater.EXPECTED_FILE).unlink(missing_ok=True)  # B6: the old app keeps running — no stale flag
        msg = f"{type(e).__name__}: {str(e)[:200]}"
        _fail(request, "Update could not start — old version kept", msg)
        raise HTTPException(502, f"Update could not start — old version kept ({msg})") from e
    return {"ok": True, "commit": res["commit"], "restarting": os.name == "nt"}


@router.get("/required")
async def required(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    """A5 (public, pre-auth): the login screen asks this to force an update before anyone can sign in.

    Returns required=True only for the desktop app with a genuinely newer desktop-latest. No secrets are exposed.
    The owner's master build and dev builds never report available (updater.is_newer), so they are never forced.
    """
    if _desktop() is None:
        return {"required": False, "commit": None, "blocked": None, "desktop": False}
    last = getattr(request.app.state, "update_last", None)
    if last is None:  # no check yet this boot — do one with the stored token so the gate is accurate at login
        token = _token(request, db)
        if token:
            try:
                last = await updater.check(request.app.state.http, token, updater.load_version())
                request.app.state.update_last = last
            except updater.UpdateError as e:
                log.warning("update.required_check_failed", error=str(e)[:200])
    avail = bool(last and last.get("available"))
    return {
        "required": avail,
        "commit": (last or {}).get("commit"),
        "blocked": (await _blocked(request, db)) if avail else None,
        "desktop": True,
    }


@router.post("/force-install")
async def force_install(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    """A5 (public, pre-auth): install the forced update from the login screen. Desktop app only (localhost);
    in server mode _desktop() is None and this refuses. Reuses the same install path as the authed button."""
    if _desktop() is None:
        raise HTTPException(409, "Installing updates only works in the Windows desktop app")
    # Security audit 2026-12-08 #8: pre-auth, so CSRF cookies do not apply. Our app always sends the x-csrf-token
    # header on POST (empty before login); a foreign web page cannot add it without a CORS preflight, which this
    # server never allows. A browser Origin that is not this host is refused too.
    origin = request.headers.get("origin")
    if CSRF_HEADER not in request.headers or (origin and urlsplit(origin).netloc != request.headers.get("host")):
        raise HTTPException(403, f"Update install must come from the {BRAND} app itself")
    return await _perform_install(request, db, "login-screen (forced update)")
