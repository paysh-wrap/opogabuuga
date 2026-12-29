"""Automation API (§13, §19): mode, pre-flight, attestation, approvals, accounts, flatten, kill switch."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.api.deps import Principal, current_user, get_db
from app.automation import state as stt
from app.automation.preflight import PreflightInput
from app.automation.preflight import run as run_preflight
from app.clock import session_date
from app.execution.adapters.base import BrokerError, conservative_mode
from app.models import Account, Attestation, Trade
from app.phases.payout_clock import payout_clock
from app.phases.phase_engine import stage_rules
from app.risk import household

router = APIRouter(prefix="/api")
KILL_PHRASE = "KILL"
FLATTEN_PHRASE = "FLATTEN ALL"


def _ctl(request: Request) -> Any:
    return request.app.state.controller


def _status(request: Request, db: Session) -> dict[str, Any]:
    c = _ctl(request)
    now = request.app.state.clock.now()
    h = request.app.state.rules
    # D168: an account whose own rule plan is missing / invalid → banner (new entries on it are blocked)
    bad = [f"account {b['account']}: {b['error']} (new entries blocked)" for b in h.bad_accounts(db)]
    rules_error = "; ".join(x for x in [h.error, *bad] if x) or None
    return {
        "mode": c.mode,
        "conservative_mode": conservative_mode(c.adapter),
        "broker": c.adapter.name,
        "attested_today": stt.attested_today(db, now),
        "entries_blocked_by_time": c.entries_blocked_by_time(),
        "approvals": [{"signal_id": a.signal_id, "expires": a.expires.isoformat()} for a in c.approvals.values()],
        "notices": c.notices[-20:],
        "rules_error": rules_error,
    }


@router.get("/automation")
def get_automation(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _status(request, db)


class ModeIn(BaseModel):
    mode: str


@router.put("/automation")
async def put_automation(
    body: ModeIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    c = _ctl(request)
    if body.mode != "OFF":
        pf = await _preflight(request, db)
        if not pf["ok"]:
            raise HTTPException(409, {"errors": [f"pre-flight failed: {', '.join(pf['failures'])}"], "preflight": pf})
    try:
        got = c.set_mode(db, body.mode, p.user.username)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    db.commit()
    await request.app.state.hub.broadcast("automation.changed", {"mode": got})
    out = _status(request, db)
    out["granted"] = got
    return out


async def _preflight(request: Request, db: Session) -> dict[str, Any]:
    st = request.app.state
    c = st.controller
    now = st.clock.now()
    from app.monitor.feed import feed_status
    from app.signals.service import today_bias

    feeds_ok = True
    for (sym, prof), ss in st.market.states.items():
        if st.rules.rules.instruments.get(sym) and st.rules.rules.instruments[sym].enabled:
            tf = 1 if prof == "TIGHT" else 5
            feeds_ok &= feed_status(ss.last_heartbeat_ms, tf, now, 2) in ("FRESH", "CLOSED")
    if not st.market.states:
        feeds_ok = False
    try:
        reconciled = not await c.reconcile(db, armed_selected_only=True)
    except BrokerError as e:  # D204: a broker read failure fails the check (never an internal error)
        reconciled = False
        c.notify("error", "Pre-flight: broker positions could not be read", str(e)[:200], "automation")
    sess = session_date(now)
    proxy = st.rules.rules.instrument("MNQ").bias_proxy
    from app.monitor.clocksync import cached_measure

    clk = await cached_measure(st)  # D99: measured (HTTP Date header); unknown never blocks
    res = run_preflight(
        PreflightInput(
            broker_ok=True,
            token_hours_left=None,
            feeds_fresh=feeds_ok,
            calendar_loaded=st.calendar(sess) is not None,
            bias_loaded=today_bias(db, sess, proxy) != "NO_TRADE",
            live=any(a.stage == "LIVE" and not a.is_sim for a in db.execute(select(Account)).scalars()),
            unconfirmed_verify=len(st.rules.verify_paths),
            reconciled=reconciled,
            orphan_orders=0,
            attested_today=stt.attested_today(db, now),
            webhook_secret_set=bool(st.settings.webhook_secret.get_secret_value()),
            clock_drift_s=clk.drift_s,
            clock_uncertainty_s=clk.uncertainty_s,
            clock_detail=clk.detail,
            rules_error=st.rules.error,
            conservative_mode=conservative_mode(c.adapter),
        )
    )
    out = {"ok": res.ok, "checks": res.checks, "failures": res.failures, "warnings": res.warnings}
    prev = getattr(st, "last_preflight", None)
    if not res.ok and (prev is None or prev.get("ok")):  # notify on the transition only (UI polls every 30 s)
        c.notify("error", "Pre-flight failed", ", ".join(res.failures)[:500], "preflight")
        c.publish("system.status", {"preflight_ok": False, "failures": res.failures})
    elif res.ok and prev is not None and not prev.get("ok"):
        c.publish("system.status", {"preflight_ok": True})
    if res.warnings and (prev is None or prev.get("warnings") != res.warnings):  # D99: optional items never block
        c.notify(
            "warn",
            "Optional item missing (not blocking)",
            "bias: no daily bias today — AI strategies skip, NOISE and the others keep trading",
            "preflight",
        )
    st.last_preflight = {**out, "at": now.isoformat()}  # shown on the Today page
    return out


@router.post("/automation/preflight")
async def preflight(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return await _preflight(request, db)


class AttestIn(BaseModel):
    confirm: bool = Field(description="I hold no positions at other firms/platforms that could hedge these")


@router.post("/attestation")
def attest(
    body: AttestIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if not body.confirm:
        raise HTTPException(422, "attestation must be confirmed")
    now = request.app.state.clock.now()
    db.add(
        Attestation(
            session_date=session_date(now),
            user_id=p.user.id,
            text="No open positions at other firms/platforms that could hedge or correlate (§1.12).",
        )
    )
    audit.record(db, request.app.state.clock, p.user.username, "attestation", session_date(now).isoformat())
    return {"attested_today": True}


# ---------- accounts ----------
class NewAccount(BaseModel):
    label: str = Field(min_length=1, max_length=64)
    stage: str = "EVAL"
    drawdown_type: str | None = None  # None → the stage default from the rules file
    balance: Decimal | None = None  # D193: None → the size of the account's rule plan (never a fixed 25K)
    tradovate_account: str | None = Field(default=None, max_length=64)  # set → REAL account (not paper)
    plan: str | None = Field(default=None, max_length=64)  # D168: rule plan file stem; None → inferred from the size


@router.post("/accounts")
def create_account(
    body: NewAccount, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    if body.stage not in ("EVAL", "FUNDED", "LIVE") or body.drawdown_type not in (None, "eod", "intraday"):
        raise HTTPException(422, "stage EVAL/FUNDED/LIVE and drawdown eod/intraday")
    real = [a for a in db.execute(select(Account).where(Account.is_sim.is_(False))).scalars()]
    if body.tradovate_account:  # Lucid household limits (config/household.yaml, CONFIRMED) apply to real Lucid accounts
        why = household.refusal(household.load_limits(), body.stage, [(a.stage, a.closed_by_firm) for a in real])
        if why:
            raise HTTPException(409, why)
    h = request.app.state.rules
    plan = _check_plan(body.plan)
    from app.risk.account_plan import resolve_plan

    try:
        plan_rules = h.rules_for_name(db, resolve_plan(plan, body.balance, h.plan, h.available_plans()))
    except Exception as e:  # missing / invalid plan file → refuse (never another plan's numbers)
        raise HTTPException(422, f"rule plan unusable: {e}") from e
    balance = body.balance if body.balance is not None else Decimal(plan_rules.account_size)  # D193
    dd = body.drawdown_type or stage_rules(plan_rules, body.stage).drawdown_type
    c = _ctl(request)
    if body.tradovate_account:
        ext = body.tradovate_account.strip().upper()
        if db.execute(select(Account).where(Account.broker_account_id == ext)).scalar_one_or_none():
            raise HTTPException(409, "account already added")
        a = c.create_paper_account(
            db, body.label, body.stage, dd, balance, p.user.username, real_id=ext, plan=plan
        )
        db.commit()
        h.ensure_account_plan(db, a)
        return {"id": a.id, "broker_account_id": ext, "paper": False}
    a = c.create_paper_account(db, body.label, body.stage, dd, balance, p.user.username, plan=plan)
    db.commit()
    h.ensure_account_plan(db, a)
    return {"id": a.id, "broker_account_id": a.broker_account_id, "paper": True}


def _check_plan(plan: str | None) -> str | None:
    """D168: an account's plan must be a file in config/rules (never a path)."""
    from app.risk.holder import RulesHolder

    if plan is None or plan == "":
        return None
    if plan not in RulesHolder.available_plans():
        raise HTTPException(422, f"unknown rule plan {plan!r} (no such file in config/rules)")
    return plan


class AccountPatch(BaseModel):
    plan: str | None = Field(default=None, max_length=64)  # D168; "" → back to inferred

    armed: bool | None = None
    selected: bool | None = None
    priority: int | None = None
    label: str | None = None
    clear_pause: str | None = None  # typed "RESUME" to clear a pause that never auto-resumes
    drawdown_type: Literal["eod", "intraday"] | None = None  # must match the account at Lucid
    mode_override: Literal["inherit", "SEMI", "OFF"] | None = None  # §13: only more restrictive than global
    hedging_violation: bool | None = None  # D182: Lucid flagged a Hedging Violation (blocks on-demand payouts)
    purchased_at: datetime | None = (
        None  # D89: when the Lucid account was bought / last reset (consistency limit 40 vs 35)
    )
    clear_purchased_at: bool = False
    tradovate_account: str | None = Field(default=None, min_length=1, max_length=64)  # D202: fix a real account's id


@router.patch("/accounts/{acct_id}")
async def patch_account(
    acct_id: int,
    body: AccountPatch,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    a = db.get(Account, acct_id)
    if a is None:
        raise HTTPException(404, "no such account")
    if body.clear_pause is not None:
        if body.clear_pause != "RESUME":
            raise HTTPException(422, 'type "RESUME" to clear the pause')
        a.paused_reason = None
    if body.armed:
        if a.paused_reason:
            raise HTTPException(409, f"account is paused: {a.paused_reason}")
        if a.closed_by_firm:
            raise HTTPException(409, "account was closed by the firm — never re-enter")
    replan = False
    if body.tradovate_account is not None and body.tradovate_account.strip() != a.broker_account_id:
        new_id = body.tradovate_account.strip()
        if a.is_sim:
            raise HTTPException(422, "paper accounts have no Tradovate account")
        if a.armed or any(t.account == a.broker_account_id for t in _ctl(request).om.trades.values()):
            raise HTTPException(409, "disarm the account and close its open trade first")
        if db.execute(select(Account).where(Account.broker_account_id == new_id)).scalar_one_or_none():
            raise HTTPException(409, f"another account already uses {new_id}")
        a.broker_account_id = new_id
    if body.drawdown_type is not None and body.drawdown_type != a.drawdown_type:
        if any(t.account == a.broker_account_id for t in _ctl(request).om.trades.values()):
            raise HTTPException(409, "close the open trade before changing drawdown type")
        a.drawdown_type = body.drawdown_type
    if body.plan is not None and (body.plan or None) != a.plan:
        new_plan = _check_plan(body.plan)
        if any(t.account == a.broker_account_id for t in _ctl(request).om.trades.values()):
            raise HTTPException(409, "close the open trade before changing the account's rule plan")
        a.plan = new_plan
        replan = True
    if body.mode_override is not None:
        a.mode_override = None if body.mode_override == "inherit" else body.mode_override
    if body.purchased_at is not None:
        if body.purchased_at.tzinfo is None:
            raise HTTPException(422, "purchased_at needs a time zone (e.g. 2025-12-01T10:00:00-05:00)")
        a.purchased_at = body.purchased_at
    elif body.clear_purchased_at:
        a.purchased_at = None
    for k in ("armed", "selected", "priority", "label", "hedging_violation"):
        v = getattr(body, k)
        if v is not None:
            setattr(a, k, v)
    audit.record(
        db,
        request.app.state.clock,
        p.user.username,
        "account.updated",
        a.broker_account_id,
        body.model_dump(mode="json", exclude_none=True),
    )
    c = _ctl(request)
    if body.armed is not None or body.clear_pause is not None:
        c.forget_no_pnl_pause(a.broker_account_id)  # D232: the owner decided; no automatic resume after this
    if body.armed and c.mode == "FULL":  # §13: an account in its first sessions of a stage may only run OFF/SEMI
        db.flush()
        if c.set_mode(db, "FULL", "automation") != "FULL":
            c.notify(
                "warn", "Automation now SEMI-AUTO", f"{a.label} is in its first sessions of {a.stage}", "automation"
            )
            c.publish("automation.changed", {"mode": c.mode})
    db.commit()
    if replan:  # D168: load the new plan once; an unusable plan blocks this account's new entries (banner)
        request.app.state.rules.ensure_account_plan(db, a)
        if request.app.state.rules.account_error(a) is None and c.fit_paper_account_to_plan(db, a, p.user.username):
            db.commit()  # D193: paper account restarted at the new plan's size
    await request.app.state.hub.broadcast("account.updated", {"id": a.id})
    return {
        "id": a.id,
        "plan": request.app.state.rules.plan_for(a),
        "plan_error": request.app.state.rules.account_error(a),
        "armed": a.armed,
        "selected": a.selected,
        "priority": a.priority,
        "paused": a.paused_reason,
        "mode_override": a.mode_override or "inherit",
    }


@router.delete("/accounts/{acct_id}")
async def delete_account(
    acct_id: int, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """D202: remove an account. Only disarmed, with no open trade; an account with trade/order/payout history is kept
    (SAVE RULE: records are never lost) and the refusal says so. Code review 2026-12-08 #11: runs under the controller
    lock (never beside an order being placed) and a real account with an open broker position is refused (its MLL /
    kill-switch watch would end); one NinjaTrader cannot read or does not show (old / wrong id, D206) still deletes."""
    ctl = _ctl(request)
    async with ctl.lock:
        return await _delete_account(acct_id, request, p, db)


async def _delete_account(acct_id: int, request: Request, p: Principal, db: Session) -> dict[str, Any]:
    from app.models import AccountStageHistory, DailyAccountStats, Fill, Order, Payout, Trade

    ctl = _ctl(request)
    a = db.get(Account, acct_id)
    if a is None:
        raise HTTPException(404, "no such account")
    if a.armed or any(t.account == a.broker_account_id for t in ctl.om.trades.values()):
        raise HTTPException(409, "disarm the account and close its open trade first")
    if not a.is_sim and a.broker_account_id in ctl.adapter.accounts:
        try:
            held = await ctl.adapter.get_positions(a.broker_account_id)
        except BrokerError:
            held = []  # not readable / not visible: nothing of ours can be there (no history is checked below)
        if held:
            raise HTTPException(409, "the account holds an open position at the broker - close it in NinjaTrader first")
    hist = [(m, list(db.execute(select(m).where(m.account_id == a.id)).scalars())) for m in (Trade, Order, Payout)]
    if any(rows for _, rows in hist) and not a.is_sim:
        raise HTTPException(409, "real account has trade history (kept for your records) - cannot delete")
    # D210: a PAPER account may be deleted with its history; every row is first copied into the audit log (never lost)
    export: dict[str, list[dict[str, str]]] = {}
    orders = dict(hist)[Order]
    fills = [f for o in orders for f in db.execute(select(Fill).where(Fill.order_id == o.id)).scalars()]
    trades, payouts = dict(hist)[Trade], dict(hist)[Payout]
    for name, rows in (("trades", trades), ("orders", orders), ("fills", fills), ("payouts", payouts)):
        export[name] = [{c.name: str(getattr(r, c.name)) for c in r.__table__.columns} for r in rows]
    for group in (fills, orders, trades + payouts):
        for r in group:
            db.delete(r)
        db.flush()
    for m in (AccountStageHistory, DailyAccountStats):
        for row in db.execute(select(m).where(m.account_id == a.id)).scalars():
            db.delete(row)
    audit.record(db, request.app.state.clock, p.user.username, "account.deleted", a.broker_account_id, export)
    db.delete(a)
    db.commit()
    await request.app.state.hub.broadcast("account.updated", {"id": acct_id})
    return {"deleted": acct_id}


class SelectionIn(BaseModel):
    count: int = Field(ge=1, le=10)
    order: list[int] = Field(default_factory=list)


@router.put("/accounts/selection")
async def selection(
    body: SelectionIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """ "Trading N of M": priority order (`order` first, then the rest as before); the first N are selected."""
    accts = {a.id: a for a in db.execute(select(Account)).scalars()}
    if any(i not in accts for i in body.order) or len(set(body.order)) != len(body.order):
        raise HTTPException(422, "order must list existing accounts once each")
    rest = sorted((a for i, a in accts.items() if i not in body.order), key=lambda a: (a.priority, a.id))
    ranked = [accts[i] for i in body.order] + rest
    for rank, a in enumerate(ranked):
        a.priority = rank
        a.selected = rank < body.count
    audit.record(
        db, request.app.state.clock, p.user.username, "account.selection", str(body.count), {"order": body.order}
    )
    db.commit()
    await request.app.state.hub.broadcast("account.updated", {"selection": body.count})
    return {"count": body.count, "order": [a.id for a in ranked], "selected": [a.id for a in ranked[: body.count]]}


# ---------- approvals / execution ----------
class ExecIn(BaseModel):
    accounts: list[int] | None = None


@router.post("/signals/{sid}/execute")
async def execute(sid: int, body: ExecIn, request: Request, p: Principal = Depends(current_user)) -> dict[str, Any]:
    c = _ctl(request)
    if c.entries_blocked_by_time():
        raise HTTPException(409, "entries are blocked after the flatten time")
    res = await c.execute(sid, p.user.username, body.accounts)
    await request.app.state.hub.broadcast("order.updated", {"signal": sid})
    return {"results": [r.__dict__ for r in res]}


@router.post("/signals/{sid}/skip")
async def skip(
    sid: int, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    _ctl(request).approvals.pop(sid, None)
    audit.record(db, request.app.state.clock, p.user.username, "approval.skipped", str(sid))
    await request.app.state.hub.broadcast("approval.expired", {"signal": sid})
    return {"skipped": sid}


# ---------- flatten / kill ----------
@router.post("/accounts/{acct_id}/flatten")
async def flatten(acct_id: int, request: Request, p: Principal = Depends(current_user)) -> dict[str, Any]:
    try:
        await _ctl(request).flatten(acct_id, p.user.username)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    await request.app.state.hub.broadcast("position.updated", {"account": acct_id})
    return {"flattened": acct_id}


class ConfirmIn(BaseModel):
    confirm: str


@router.post("/flatten-all")
async def flatten_all(body: ConfirmIn, request: Request, p: Principal = Depends(current_user)) -> dict[str, Any]:
    if body.confirm != FLATTEN_PHRASE:
        raise HTTPException(422, f'type "{FLATTEN_PHRASE}" to confirm')
    await _ctl(request).flatten_all(p.user.username)
    await request.app.state.hub.broadcast("position.updated", {"all": True})
    return {"flattened": "all"}


@router.post("/kill-switch")
async def kill(body: ConfirmIn, request: Request, p: Principal = Depends(current_user)) -> dict[str, Any]:
    if body.confirm != KILL_PHRASE:
        raise HTTPException(422, f'type "{KILL_PHRASE}" to confirm')
    await _ctl(request).kill_switch(p.user.username)
    return {"killed": True}


def _payout(request: Request, db: Session, a: Account, bal: Decimal, opnl: Decimal) -> dict[str, Any] | None:
    """FUNDED: payout countdown + amount needed + go-live trigger left today. LIVE: next payout time only."""
    if a.stage not in ("FUNDED", "LIVE"):
        return None
    r = request.app.state.rules.rules
    now = request.app.state.clock.now()
    pr = r.funded.payout
    c = payout_clock(
        stage=a.stage,
        balance=bal,
        today_pnl=stt.day_stats(db, a, now).day_profit + opnl,
        now=now,
        frequency=r.payouts.frequency,
        check_time=r.payouts.check_time,
        buffer=pr.buffer,
        min_request=pr.min_request,
        live_trigger=r.funded.max_daily_profit_live_trigger,
        session_check_time=r.payouts.session_check_time,
    )
    funded = a.stage == "FUNDED"
    return {
        "next_check": c.next_check.isoformat() if c.next_check else None,
        "seconds_left": c.seconds_left,
        "eligible": str(c.eligible) if funded else None,
        "needed": str(c.needed) if funded else None,
        "live_trigger_left": str(c.live_trigger_left) if c.live_trigger_left is not None else None,
        "pending": stt.payout_pending(db, a, now),
        "payouts_done": (done := stt.payouts_processed(db, a)),
        "payouts_to_live": r.funded.payouts_to_live if funded else None,
        "payouts_live_review": r.funded.payouts_live_review if funded else None,
        "live_ready": funded and done >= max(1, r.funded.payouts_to_live or 1),
    }


@router.get("/safety")
def safety(request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    """Session 14 safety states in plain language for the banners: unmanaged position after a restart, feed lost,
    missed NOISE check minutes, exits waiting for the broker."""
    from app.signals import recovery

    st = request.app.state
    out: dict[str, Any] = _ctl(request).safety_status(db)
    out["missed_checks"] = recovery.missed_checks(db, st.rules.rules, st.clock.now())
    return out


@router.get("/positions")
async def positions(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    c = _ctl(request)
    marks = {p["signal_id"]: p["reason"] for p in c.safety_status(db)["pending_exits"]}

    def pending_exit(ext: str, symbol: str) -> str | None:
        for t in c.om.trades.values():
            if t.account == ext and t.symbol == symbol:
                why = t.closing or c._pending_exits.get(t.trade_id) or marks.get(t.signal_id)
                if why:
                    return str(why)
        return None

    out = []
    for a in db.execute(select(Account)).scalars():
        if a.broker_account_id not in c.adapter.accounts:
            continue
        try:
            bal = await c.adapter.get_balance(a.broker_account_id)
            pos = await c.adapter.get_positions(a.broker_account_id)
            opnl = c.adapter.open_pnl(a.broker_account_id)
        except BrokerError as e:
            out.append({"account_id": a.id, "label": a.label, "error": str(e), "positions": []})
            continue
        out.append(
            {
                "account_id": a.id,
                "label": a.label,
                "balance": str(bal),
                "open_pnl": str(opnl),
                "mll": str(a.mll),
                "positions": [
                    {
                        "symbol": x.symbol,
                        "qty": x.qty,
                        "avg": str(x.avg_price),
                        "exit_pending": pending_exit(a.broker_account_id, x.symbol),
                    }
                    for x in pos
                ],
                "payout": _payout(request, db, a, bal, opnl),
            }
        )
    return {"accounts": out}


@router.get("/trades")
def trades(_: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.execute(select(Trade).order_by(Trade.id.desc()).limit(200)).scalars()
    return {
        "trades": [
            {
                "id": t.id,
                "account_id": t.account_id,
                "symbol": t.symbol,
                "direction": t.direction,
                "qty": t.qty,
                "entry": str(t.entry),
                "exit": str(t.exit) if t.exit else None,
                "pnl": str(t.pnl_usd) if t.pnl_usd is not None else None,
                "net_r": str(t.net_r) if t.net_r is not None else None,
                "guard_on": t.guard_on,
                "risk_profile": t.risk_profile_kind,
                "exit_reason": t.exit_reason,
                "opened_at": t.opened_at.isoformat(),
                "closed_at": t.closed_at.isoformat() if t.closed_at else None,
            }
            for t in rows
        ]
    }
