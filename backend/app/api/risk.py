"""Risk management API (§11, §19): My Settings, Impact Preview, versions/rollback, Evaluation Mode, Firm Rules."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Principal, current_user, get_db
from app.models import Account, RiskProfile, RuleProfile
from app.payouts.service import consistency_view
from app.phases.phase_engine import stage_rules
from app.risk import household
from app.risk import settings_store as ss
from app.risk.eval_mode import eval_mode_effective
from app.risk.fast_eval import fast_eval_effective
from app.risk.validation import validate

router = APIRouter(prefix="/api")


def _err(e: ss.SettingsError) -> HTTPException:
    return HTTPException(422, {"errors": e.errors, "warnings": e.validation.warnings if e.validation else []})


def _settings_view(request: Request) -> dict[str, Any]:
    h = request.app.state.rules
    r = h.rules
    v = validate(r)
    current = {k: ss._norm(ss._get(r.model_dump(), k)) for k in sorted(ss.MY_SETTINGS_KEYS)}
    return {
        "version": h.standard_version,
        "settings": current,
        "editable_keys": sorted(ss.MY_SETTINGS_KEYS),
        "validation": {"ok": v.ok, "errors": v.errors, "warnings": v.warnings, "dll_tests": v.dll_tests},
        "eval_mode_on": h.eval_mode_on,
        "error": h.error,
    }


@router.get("/risk/settings")
def get_settings_(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    return _settings_view(request)


class SaveIn(BaseModel):
    changes: dict[str, Any]
    note: str = ""
    confirm_over_11: bool = False


@router.put("/risk/settings")
async def put_settings(
    body: SaveIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    st = request.app.state
    try:
        row, _ = ss.save_my_settings(
            db, st.rules.base, st.clock, p.user.username, body.changes, body.note, body.confirm_over_11
        )
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.settings_changed", {"version": row.version})
    return _settings_view(request)


class PreviewIn(BaseModel):
    changes: dict[str, Any] = Field(default_factory=dict)
    kind: str = "standard"


@router.post("/risk/preview")
def preview(
    body: PreviewIn, request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Instant Impact Preview of unsaved changes (nothing is stored)."""
    st = request.app.state
    bad = sorted(set(body.changes) - ss.MY_SETTINGS_KEYS)
    if bad:
        raise HTTPException(422, {"errors": [f"not editable: {', '.join(bad)}"], "warnings": []})
    cur = ss.latest(db, "standard")
    firm = ss.latest_firm(db)
    merged = {**(cur.settings if cur else {}), **{k: ss._norm(v) for k, v in body.changes.items()}}
    try:
        cfg, v = ss.build(ss.merged_raw(st.rules.base, firm.body_overrides() if firm else {}, merged))
    except ss.SettingsError as e:
        return {"valid": False, "errors": e.errors, "warnings": e.validation.warnings if e.validation else []}
    return {
        "valid": True,
        "errors": [],
        "warnings": v.warnings,
        "needs_second_confirmation": v.needs_second_confirmation,
        "preview": ss.impact_preview(cfg, "evaluation" if body.kind == "evaluation" else "standard"),
    }


@router.get("/risk/versions")
def versions(_: Principal = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    rows = db.execute(select(RiskProfile).order_by(RiskProfile.kind, RiskProfile.version.desc())).scalars()
    return {
        "versions": [
            {
                "kind": r.kind,
                "version": r.version,
                "author": r.author,
                "note": r.note,
                "diff": r.diff,
                "active": r.active,
                "at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/risk/rollback/{version}")
async def do_rollback(
    version: int, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    st = request.app.state
    try:
        ss.rollback(db, st.rules.base, st.clock, p.user.username, version)
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.settings_changed", {"version": st.rules.standard_version})
    return _settings_view(request)


# ---------- Evaluation Mode (§11C) ----------
def _eval_accounts(db: Session) -> list[Account]:
    return list(db.execute(select(Account).where(Account.stage == "EVAL")).scalars())


@router.get("/risk/eval-mode")
def get_eval_mode(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app.eval_odds import odds_view

    h = request.app.state.rules
    on = h.eval_mode_on
    accts = _eval_accounts(db)
    eod = h.rules.strategy.eod_closed_balance
    return {
        "enabled": on,
        # D137: pass / bust of the active plan's Regular (capped) and High-risk size tables, current EOD toggle
        "odds": {t: odds_view(h.plan, t, eod) for t in ("regular", "high")},
        "has_eval_accounts": bool(accts),
        "confirm_phrase": ss.EVAL_MODE_PHRASE,
        "accounts": [
            {
                "id": a.id,
                "label": a.label or a.broker_account_id,
                "override": a.eval_mode,
                "effective": eval_mode_effective(a.stage, a.eval_mode, on),
            }
            for a in accts
        ],
    }


class EvalModeIn(BaseModel):
    enabled: bool
    confirm: str = ""


@router.put("/risk/eval-mode")
async def put_eval_mode(
    body: EvalModeIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    st = request.app.state
    try:
        ss.set_eval_mode(db, st.clock, p.user.username, body.enabled, body.confirm, bool(_eval_accounts(db)))
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.eval_mode.changed", {"enabled": body.enabled, "by": p.user.username})
    return get_eval_mode(request, p, db)


@router.post("/risk/eval-mode/preview")
def eval_mode_preview(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    r = request.app.state.rules.rules
    return {"on": ss.impact_preview(r, "evaluation"), "off": ss.impact_preview(r, "standard")}


# ---------- Fast Evaluation (D87, EVAL stage only) ----------
def _fast_view(request: Request, db: Session) -> dict[str, Any]:
    h = request.app.state.rules
    accts = _eval_accounts(db)
    return {
        "enabled": h.fast_eval_on,
        "has_eval_accounts": bool(accts),
        "confirm_phrase": ss.FAST_EVAL_PHRASE,
        "config": ss._norm(h.rules.fast_eval.model_dump()),
        "verify": [p for p in h.verify_paths if p.startswith("fast_eval.")],
        "accounts": [
            {
                "id": a.id,
                "label": a.label or a.broker_account_id,
                "effective": fast_eval_effective(a.stage, h.fast_eval_on),
            }
            for a in accts
        ],
    }


@router.get("/risk/fast-eval")
def get_fast_eval(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _fast_view(request, db)


@router.put("/risk/fast-eval")
async def put_fast_eval(
    body: EvalModeIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    st = request.app.state
    try:
        ss.set_fast_eval(db, st.clock, p.user.username, body.enabled, body.confirm, bool(_eval_accounts(db)))
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.fast_eval.changed", {"enabled": body.enabled, "by": p.user.username})
    return _fast_view(request, db)


@router.post("/risk/fast-eval/preview")
def fast_eval_preview(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    h = request.app.state.rules
    return ss.fast_eval_preview(h.rules, h.plan)


class AcctEvalIn(BaseModel):
    override: str


@router.patch("/accounts/{acct_id}/eval-mode")
async def patch_account_eval_mode(
    acct_id: int,
    body: AcctEvalIn,
    request: Request,
    p: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    st = request.app.state
    if body.override not in ("inherit", "on", "off"):
        raise HTTPException(422, "override must be inherit, on or off")
    a = db.get(Account, acct_id)
    if a is None:
        raise HTTPException(404, "no such account")
    if a.stage != "EVAL" and body.override == "on":
        raise HTTPException(422, "Evaluation Mode applies to EVAL accounts only")
    from app import audit

    audit.record(db, st.clock, p.user.username, "risk.eval_mode.account", str(a.id), {"override": body.override})
    a.eval_mode = body.override
    db.commit()
    await st.hub.broadcast("risk.eval_mode.changed", {"account": a.id, "override": body.override})
    return {
        "id": a.id,
        "override": a.eval_mode,
        "effective": eval_mode_effective(a.stage, a.eval_mode, st.rules.eval_mode_on),
    }


# ---------- Firm Rules (§11A) ----------
class FirmIn(BaseModel):
    changes: dict[str, Any] = Field(default_factory=dict)
    verify: list[str] = Field(default_factory=list)
    confirm: str
    note: str


@router.put("/rules")
async def put_rules(
    body: FirmIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    st = request.app.state
    try:
        row: RuleProfile = ss.save_firm_rules(
            db, st.rules.base, st.clock, p.user.username, body.changes, body.verify, body.confirm, body.note
        )
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.settings_changed", {"firm_version": row.version})
    h = st.rules
    return {"firm_version": h.firm_version, "verify_paths": h.verify_paths, "verified_paths": h.verified_paths}


def _consistency_pct(r: Any, stage: str) -> str | None:
    """The largest-day % rule that applies to this account's stage under the current plan (None = no rule)."""
    if stage == "EVAL":
        pct = r.eval.consistency_max_day_pct
    elif stage == "FUNDED":
        pct = r.internal.funded_consistency_pct if r.internal.consistency_on_funded else None
    else:
        pct = None
    return str(pct) if pct is not None else None


@router.get("/accounts")
def list_accounts(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    h = request.app.state.rules
    on = h.eval_mode_on
    rows = list(db.execute(select(Account).order_by(Account.priority, Account.id)).scalars())
    lim = household.load_limits()
    real = [(a.stage, a.closed_by_firm) for a in rows if not a.is_sim]
    return {
        "household": {  # CONFIRMED limits (config/household.yaml): counts are real Lucid accounts, not closed by the firm
            "max_active_funded": lim.max_active_funded, "max_active_live": lim.max_active_live,
            "max_total": lim.max_total_real, "status": lim.status, "source": lim.source, "active": household.counts(real),
        },
        "active_plan": h.plan,  # D168: the plan the Risk page edits
        "plans": list_plans(request, _)["plans"],  # D168: dropdown options (files in config/rules)
        "accounts": [
            {
                "id": a.id,
                "broker_account_id": a.broker_account_id,
                "label": a.label,
                "stage": a.stage,
                "paper": a.is_sim,
                "drawdown_type": a.drawdown_type,
                "plan": h.plan_for(a),  # D168: effective plan (explicit, else inferred from the size)
                "plan_explicit": a.plan,
                "plan_error": h.account_error(a),
                "drawdown_expected": (exp := stage_rules(h.rules_for(a), a.stage).drawdown_type),
                "drawdown_check": None
                if a.drawdown_type == exp
                else f"{a.stage} accounts at Lucid normally use {exp.upper()} — confirm this account is "
                f"{a.drawdown_type.upper()} in your Lucid dashboard",
                "dll_enabled": a.dll_enabled,
                "eval_mode": a.eval_mode,
                "eval_mode_effective": eval_mode_effective(a.stage, a.eval_mode, on),
                "armed": a.armed,
                "selected": a.selected,
                "priority": a.priority,
                "mll_locked": a.mll_locked,
                "paused_reason": a.paused_reason,
                "mode_override": a.mode_override or "inherit",
                "consistency_pct": _consistency_pct(h.rules_for(a), a.stage),
                "hedging_violation": a.hedging_violation,  # D182
                "purchased_at": a.purchased_at.isoformat() if a.purchased_at else None,  # D89
                "payout_consistency": consistency_view(db, h, a),
            }
            for a in rows
        ],
    }


PLAN_PREFIXES = ("lucid_pro_", "lucid_flex_")  # only regular Lucid Pro/Flex plans are offered


@router.get("/plans")
def list_plans(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    """Lucid plans available as rule files (config/rules/*.yaml) and the one in use."""
    from app.risk.holder import RULES_DIR

    out = []
    for f in sorted(RULES_DIR.glob("*.yaml")):
        if not f.stem.startswith(PLAN_PREFIXES):
            continue
        first = f.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        out.append({"id": f.stem, "title": first})
    return {"current": request.app.state.rules.plan, "plans": out}


class PlanIn(BaseModel):
    plan: str


@router.put("/plans")
async def set_plan(
    body: PlanIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app import audit
    from app.automation import state as stt
    from app.risk.holder import RULES_DIR

    st = request.app.state
    if not body.plan.startswith(PLAN_PREFIXES) or "/" in body.plan or not (RULES_DIR / f"{body.plan}.yaml").is_file():
        raise HTTPException(404, "no such plan")
    if st.controller.om.trades:
        raise HTTPException(409, "close open trades before switching plan")
    stt.set_setting(db, "rules.plan", body.plan, st.clock.now())
    audit.record(db, st.clock, p.user.username, "rules.plan", body.plan, {"from": st.rules.plan})
    db.commit()
    st.rules.refresh(db)
    if st.rules.error:
        raise HTTPException(422, st.rules.error)
    await st.hub.broadcast("risk.settings_changed", {"plan": body.plan})
    return list_plans(request, p)


MARKETS = {"MGC": "Gold", "MNQ": "Nasdaq"}  # user: gold + Nasdaq micros only


@router.get("/markets")
def markets(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    from app.clock import session_date
    from app.contracts import order_contract

    r = request.app.state.rules.rules
    today = session_date(request.app.state.clock.now())
    return {
        "markets": [
            {
                "symbol": k,
                "name": n,
                "enabled": r.instruments[k].enabled,
                "tick_value": str(r.instruments[k].tick_value),
                "chart": r.instruments[k].tv_symbol,  # TradingView signals
                "contract": order_contract(k, r.instruments[k].contract, today),  # real futures contract for orders
            }
            for k, n in MARKETS.items()
            if k in r.instruments
        ]
    }


class MarketIn(BaseModel):
    symbol: str
    enabled: bool


@router.put("/markets")
async def set_market(
    body: MarketIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app import audit
    from app.automation import state as stt

    st = request.app.state
    if body.symbol not in MARKETS or body.symbol not in st.rules.rules.instruments:
        raise HTTPException(404, "unknown market")
    cur = stt.get_setting(db, "instruments.enabled")
    tog = dict(cur) if isinstance(cur, dict) else {}
    tog[body.symbol] = body.enabled
    stt.set_setting(db, "instruments.enabled", tog, st.clock.now())
    audit.record(db, st.clock, p.user.username, "market.toggle", body.symbol, {"enabled": body.enabled})
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.settings_changed", {"market": body.symbol})
    return markets(request, p)


class LowRiskIn(BaseModel):
    enabled: bool


@router.get("/risk/low-risk")
def get_low_risk(request: Request, _: Principal = Depends(current_user)) -> dict[str, Any]:
    i = request.app.state.rules.rules.internal
    return {
        "enabled": request.app.state.rules.low_risk,
        "risk_pct": {k: str(v) for k, v in i.risk_pct_by_score.items()},
        "max_losses_per_day": i.max_consecutive_losses_per_day,
        "max_trades_per_day": i.max_trades_per_day,
    }


@router.put("/risk/low-risk")
async def put_low_risk(
    body: LowRiskIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app import audit
    from app.automation import state as stt

    st = request.app.state
    stt.set_setting(db, "risk.low_risk", body.enabled, st.clock.now())
    audit.record(db, st.clock, p.user.username, "risk.low_risk", "household", {"enabled": body.enabled})
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.settings_changed", {"low_risk": body.enabled})
    return get_low_risk(request, p)


# ---------- D180: Fast Pass on FUNDED / LIVE (per-stage switch, default OFF, UNVERIFIED) ----------
FAST_PASS_WARNING = (
    "Funded study (docs/results): evaluation sizes still earned about $300-1,560 per account per 120 days in "
    "2024-26, but 20-43% of 25K/50K/100K funded accounts were lost within 120 days; funded sizing is UNVERIFIED."
)
FAST_PASS_GUARDS = [
    "Daily loss limit (plan value; LucidScale 60% of peak end-of-day profit where configured)",
    "Max loss limit with end-of-day trail and lock",
    "Kill switch ($50 from the limit on Pro)",
    "Funded payout consistency (largest day / cycle profit, 35% unless the purchase date is known)",
    "News hard breach: flat 1 min before to 1 min after, no entry across a release, calendar failure blocks entries",
    "Early-close days: no entries 45 min and flat 20 min before the close",
    "Flat 16:40 / 16:44 ET, one position per account, household hedge lock, max trades per day",
    "$6,000-day live-move rule and the hold rule",
    "Sizes only shrink or skip: never larger than the evaluation setup or any funded / live cap",
]


def _fp_accounts(db: Session, stage: str) -> list[Account]:
    return list(db.execute(select(Account).where(Account.stage == stage)).scalars())


async def _fp_view(request: Request, db: Session) -> dict[str, Any]:
    from app.api.live import live_inputs
    from app.risk.live_gate import live_allowed

    h = request.app.state.rules
    live_ok = live_allowed(await live_inputs(request, db))
    return {
        "warning": FAST_PASS_WARNING,
        "guards": FAST_PASS_GUARDS,
        "unverified": True,
        "applies": "next NEW trade only",
        "stages": {
            "FUNDED": {
                "enabled": h.fast_pass_funded_on,
                "accounts": len(_fp_accounts(db, "FUNDED")),
                "confirm_phrase": ss.FAST_PASS_PHRASES["FUNDED"],
                "blocked": None,
            },
            "LIVE": {
                "enabled": h.fast_pass_live_on,
                "accounts": len(_fp_accounts(db, "LIVE")),
                "confirm_phrase": ss.FAST_PASS_PHRASES["LIVE"],
                "blocked": None if live_ok else "LIVE gates are not all passing (Live-Readiness Checklist)",
            },
        },
    }


@router.get("/risk/fast-pass-stage")
async def get_fast_pass_stage(
    request: Request, _: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return await _fp_view(request, db)


@router.put("/risk/fast-pass-stage/{stage}")
async def put_fast_pass_stage(
    stage: str, body: EvalModeIn, request: Request, p: Principal = Depends(current_user), db: Session = Depends(get_db)
) -> dict[str, Any]:
    from app.api.live import live_inputs
    from app.risk.live_gate import live_allowed

    from app.api.dev import ankh_unlocked

    if not ankh_unlocked(db):  # D199: funded / live fast pass = developer mode only
        raise HTTPException(403, "funded / live fast pass is changed in developer mode only")
    st = request.app.state
    stage = stage.upper()
    live_ok = bool(body.enabled and stage == "LIVE" and live_allowed(await live_inputs(request, db)))
    try:
        ss.set_fast_pass_stage(
            db, st.clock, p.user.username, stage, body.enabled, body.confirm, bool(_fp_accounts(db, stage)), live_ok
        )
    except ss.SettingsError as e:
        raise _err(e) from e
    db.commit()
    st.rules.refresh(db)
    await st.hub.broadcast("risk.fast_pass_stage.changed", {"stage": stage, "enabled": body.enabled})
    return await _fp_view(request, db)
