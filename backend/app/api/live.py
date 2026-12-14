"""Live-Readiness API (§1.5). Shows the checklist; the toggle needs the typed phrase. Turning OFF is one click."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.api.automation import _preflight
from app.api.deps import Principal, current_user, get_db
from app.automation import state as stt
from app.clock import session_date
from app.config import RulesConfig
from app.execution.adapters.base import conservative_mode
from app.models import ApiCredential, Notification, Signal, Trade
from app.risk.live_gate import (
    LIVE_PHRASE,
    MIN_PAPER_SESSIONS,
    READINESS_MODES,
    LiveInputs,
    PaperDay,
    can_enable_toggle,
    checklist,
    clean_paper_sessions,
    live_allowed,
)

router = APIRouter(prefix="/api")
READINESS_KEY = "live.readiness_check"
LOOKBACK_DAYS = 400  # paper sessions older than this are not counted


def active_strategies(r: RulesConfig) -> set[str]:
    st = r.strategy
    on = {"NOISE": st.noise, "PM_FADE": st.pm_fade, "AI_BIAS": st.ai_bias, "AI_DUO": st.ai_duo}
    on["ORDER_FLOW"] = st.order_flow
    on["JJ_FPT"] = st.jj_fpt
    on["GALA_PA"] = st.gala_pa
    on["CONTI_ORB"] = st.conti_orb
    on["CONTI_VWAP"] = st.conti_vwap
    on["OKALA_8020"] = st.okala_8020
    on["BRUNI_STRUCTURE"] = st.bruni_structure
    on["CANDACE_ICT"] = st.candace_ict
    on["MGC_NOISE"] = on["MGC_CANDACE"] = st.mgc_noise_candace  # D165
    on["LATE_DAY"] = st.fast_pass_late_day  # D166
    on["MGC_LATE_DAY"] = st.mgc_noise_candace and st.fast_pass_late_day  # D184
    on["ORDER_FLOW_AUCTION"] = st.order_flow and st.order_flow_cfg.auction.enabled
    return {k for k, v in on.items() if v}


def paper_days(db: Session, r: RulesConfig, now: datetime) -> list[PaperDay]:
    """B1: per CME session, closed PAPER trades of the strategies that are ON now, and error banners raised."""
    since = now - timedelta(days=LOOKBACK_DAYS)
    active = active_strategies(r)
    trades: Counter[date] = Counter()
    rows = db.execute(
        select(Trade.opened_at, Signal.features)
        .join(Signal, Signal.id == Trade.signal_id)
        .where(Trade.mode == "PAPER", Trade.closed_at.is_not(None), Trade.opened_at >= since)
    ).all()
    for opened, feats in rows:
        if (feats or {}).get("strategy") in active:
            trades[session_date(opened)] += 1
    errors = Counter(
        session_date(at)
        for (at,) in db.execute(
            select(Notification.created_at).where(Notification.level == "error", Notification.created_at >= since)
        ).all()
    )
    return [PaperDay(d, trades[d], errors[d]) for d in sorted(set(trades) | set(errors))]


def readiness_mode(db: Session) -> str:
    m = stt.get_setting(db, READINESS_KEY, "paper_sessions")
    return m if m in READINESS_MODES else "paper_sessions"


def _bridge_connected(bridges: dict[str, ApiCredential], st: Any) -> bool:
    """D194: exactly one bridge saved. CrossTrade counts once its key tested OK; AnkhReflect only while its add-on is
    connected right now. Both saved = ambiguous = not connected (no live broker is attached either)."""
    if len(bridges) != 1:
        return False
    if "ankhreflect" in bridges:
        link = getattr(st, "ankh_link", None)
        return bool(link is not None and link.connected)
    return bridges["crosstrade"].status == "connected"


async def live_inputs(request: Request, db: Session) -> LiveInputs:
    st = request.app.state
    c = st.controller
    bridges = {
        c.provider: c
        for c in db.execute(
            select(ApiCredential).where(ApiCredential.provider.in_(("crosstrade", "ankhreflect")))
        ).scalars()
    }
    pf = await _preflight(request, db)
    now = st.clock.now()
    return LiveInputs(
        toggle_on=bool(stt.get_setting(db, "live_toggle", False)),
        broker_name=c.adapter.name,
        broker_reads_back=not conservative_mode(c.adapter),
        broker_connected=_bridge_connected(bridges, st),
        paper_sessions=clean_paper_sessions(paper_days(db, st.rules.rules, now), session_date(now)),
        readiness_mode=readiness_mode(db),
        unconfirmed_verify=len(st.rules.verify_paths),
        preflight_ok=bool(pf["ok"]),
        rules_error=st.rules.error,
    )


async def _view(request: Request, db: Session) -> dict[str, Any]:
    i = await live_inputs(request, db)
    return {
        "live": live_allowed(i),
        "toggle_on": i.toggle_on,
        "phrase": LIVE_PHRASE,
        "checklist": checklist(i),
        "readiness": {"mode": i.readiness_mode, "sessions": i.paper_sessions, "needed": MIN_PAPER_SESSIONS},
        "ankhreflect": ankh_status(request.app.state, db),
    }


def ankh_status(st: Any, db: Session) -> dict[str, Any] | None:
    """D194: AnkhReflect add-on state for the Live panel (None when no pairing secret is saved). No secrets."""
    if db.execute(select(ApiCredential).where(ApiCredential.provider == "ankhreflect")).scalar_one_or_none() is None:
        return None
    link = getattr(st, "ankh_link", None)
    if link is None:
        return None
    return {
        "connected": link.connected,
        "version": link.version,
        "accounts": list(link.accounts),
        "last_frame_at": link.last_frame_at.isoformat() if link.last_frame_at else None,
        "disconnects": link.disconnects,
        "addon_rtt_ms": link.addon_rtt_ms,
    }


@router.get("/live")
async def get_live(request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)) -> Any:
    return await _view(request, db)


class LiveIn(BaseModel):
    enabled: bool
    confirm: str = ""


@router.put("/live")
async def put_live(
    body: LiveIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> Any:
    if body.enabled and not can_enable_toggle(body.confirm):
        raise HTTPException(422, f"type {LIVE_PHRASE!r} to enable live trading")
    now = request.app.state.clock.now()
    stt.set_setting(db, "live_toggle", body.enabled, now)
    audit.record(db, request.app.state.clock, p.user.username, "live.toggle", "household", {"enabled": body.enabled})
    db.commit()
    await request.app.state.hub.broadcast("live.changed", {"toggle_on": body.enabled})
    return await _view(request, db)


class ReadinessIn(BaseModel):
    mode: Literal["paper_sessions", "off"]


@router.put("/live/readiness")
async def put_readiness(
    body: ReadinessIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> Any:
    """B1 toggle: "off" skips ONLY the paper-sessions item; every other live gate (server flag, typed phrase,
    broker, VERIFY, pre-flight, rules) still applies. Each change is audit-logged."""
    from app.api.dev import ankh_unlocked

    if not ankh_unlocked(db):  # D199: developer mode only
        raise HTTPException(403, "the readiness check is changed in developer mode only")
    before = readiness_mode(db)
    stt.set_setting(db, READINESS_KEY, body.mode, request.app.state.clock.now())
    audit.record(
        db,
        request.app.state.clock,
        p.user.username,
        "live.readiness_check",
        "household",
        {"from": before, "to": body.mode},
    )
    db.commit()
    await request.app.state.hub.broadcast("live.changed", {"readiness": body.mode})
    return await _view(request, db)
