"""D98 Order Flow chart page: footprint (per-price bid/ask), bar delta, CVD, session volume profile, prior-session
value, round numbers, premium/discount and stored ORDER_FLOW alert markers. Read-only, display only.

D253: when the indicator sends FOOTPRINT messages (TradingView's real per-price volume of each 5-minute bar), the page
uses 5-minute bars and those real numbers. Bars without one, and sessions before it, come from the 1-minute bars the
app holds (TradingView heartbeats / replay bars) and their buy/sell split is ESTIMATED (engine/footprint.py); every bar
and every response says which (`source`, `estimated`, `note`). Nothing is fetched from outside. Sessions are CME Globex
days: 18:00 ET → 17:00 ET, keyed by the ET date they end on."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Principal, current_user, get_db
from app.clock import ET
from app.engine import footprint as FP
from app.models import AuditLog, Bar, Event

router = APIRouter(prefix="/api")

SYMBOLS = ("MNQ", "MGC")
# display-only chart settings (NOT trading rules): row height in ticks and the round-number step
ROW_TICKS = {"MNQ": 4, "MGC": 2}
ROUND_STEP = {"MNQ": Decimal(50), "MGC": Decimal(10)}
LOOKBACK = timedelta(days=10)
LABELS = {
    "ABSORPTION": "Absorption",
    "DELTA_DIVERGENCE": "Exhaustion (delta divergence)",
    "STACKED_IMBALANCE": "Aggression (stacked imbalance)",
    "SWEEP": "Sweep",
    "POC_MAGNET": "POC magnet",
}
NOTE = "ESTIMATED from bars — not true order flow"
NOTE_REAL = "REAL footprint from TradingView (CME volume), 5-minute bars"
FP_MS = 300_000  # a FOOTPRINT message describes one 5-minute bar
LIVE_AFTER_S = 150  # one message a minute while the market trades; older than this = the page says it is not live


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def session_of(close_time: datetime) -> date:
    """CME day: a bar closing at/after 18:00 ET belongs to the NEXT ET date."""
    et = _utc(close_time).astimezone(ET)
    return (et + timedelta(hours=6)).date()


def _s(x: Decimal | None) -> str | None:
    return None if x is None else str(x)


def _profile(p: FP.Profile) -> dict[str, Any]:
    return {
        "rows": [{"p": str(px), "v": str(v)} for px, v in p.rows],
        "poc": _s(p.poc),
        "vah": _s(p.vah),
        "val": _s(p.val),
        "hvn": [str(x) for x in p.hvn],
        "lvn": [str(x) for x in p.lvn],
    }


AR_KEYS = (
    "env", "location_zone", "fib", "value_side", "path_zone", "path_side", "delta_source", "confirm_time",
    "close_pos", "cvd_slope", "open_vs_value", "prior_va_width_atr",  # D108 Casper fields
    "key_level_type",  # D247
    "htf_1h", "htf_4h",  # D253
)  # fmt: skip
SKIP_LABELS = {  # D101 skip reason codes of the Order Flow strategy (engine/order_flow.py), by AR layer
    "OF_COMPRESSION": "Environment: compression / low participation — no trade",
    "OF_ENVIRONMENT": "Environment not allowed by the plan",
    "OF_HTF_AGAINST": "Bias: against the 4-hour structure",
    "OF_LOCATION": "Location: no fib zone / value edge / key level (or reversal invalidated)",
    "OF_PATH_UNKNOWN": "Path: Asia range zone unknown",
    "OF_PATH_EXHAUSTED": "Path: move already beyond the Asia + ATR zone limit",
    "OF_NO_CONFIRM": "Confirmation: no (recent) confirmation candle",
    "OF_DELTA_ESTIMATED": "Confirmation: estimated delta only (real delta required)",
    # D108 Casper 4h course refinements (TEACHER_RULES_4H.md), layer CASPER
    "OF_CASPER_PRICE_CONFIRMS": "Casper: entry candle did not close away from the trapped side",
    "OF_CASPER_STACKED": "Casper: stacked imbalance too short to count as aggression",
    "OF_CASPER_CVD": "Casper: CVD does not confirm (the other side gets no return)",
    "OF_CASPER_CONDITION": "Casper: against the open vs prior value-area lean",
    "OF_CASPER_BUNCHED": "Casper: levels bunched (narrow prior value area) — no trade",
    "OF_CASPER_ROUND_STOP": "Casper: stop moved off the round number no longer fits risk / R:R",
    "OF_OLD_INDICATOR": "Old 1-minute indicator: add the 5-minute 'Paytience Order Flow' script",
    "OF_AFTER_CUTOFF": "After the daily entry cutoff",
}


def casper_rules(c: Any) -> list[dict[str, Any]]:
    """D108: the Casper 4h-course refinements as configured (strategy.order_flow_cfg.casper)."""
    steps = ", ".join(f"{k} {v}" for k, v in c.round_step.items())
    return [
        {"key": "PRICE_CONFIRMS", "on": c.price_confirms,
         "rule": f"entry candle closes away from the trapped side (≥ {c.close_pos_min} of its range)"},
        {"key": "STACKED", "on": c.stacked_definition,
         "rule": f"stacked imbalance needs ≥ {c.min_stacked} diagonal imbalances in a row"},
        {"key": "CVD", "on": c.cvd_confirm, "rule": "CVD over the last bars moves in the trade direction"},
        {"key": "CONDITION", "on": c.condition,
         "rule": "no trade against the RTH open vs prior value lean"
         f"{'' if c.inside_value_ok else '; open inside value = no trade'}"},
        {"key": "BUNCHED", "on": c.bunched,
         "rule": f"no trade when the prior value area < {c.min_va_width_atr} × daily ATR(20)"},
        {"key": "ROUND_STOP", "on": c.round_stop,
         "rule": f"stop {c.round_buffer_ticks} ticks beyond a nearby round number ({steps})"},
    ]  # fmt: skip


def ar_rules(rules: Any) -> dict[str, Any]:
    """D101: the AR-Model layer rules as configured in the plan file (strategy.order_flow_cfg.ar)."""
    r = rules.strategy
    a = r.order_flow_cfg.ar
    return {
        "enabled": r.order_flow,
        "paper_only": r.order_flow_cfg.paper_only,
        "verified": False,
        "layers": [
            {
                "key": "ENVIRONMENT",
                "on": True,
                "rule": f"trade only in {' / '.join(a.allowed_envs)}; COMPRESSION = no trade"
                f"{'; never against the 4-hour structure' if a.htf_filter else ''}",
            },
            {
                "key": "LOCATION",
                "on": a.location_filter,
                "rule": f"{'ANY ONE of' if a.location_mode == 'ANY' else 'ALL of'}: fib {a.fib_min}–{a.fib_max}, "
                f"{a.value_side.replace('_', ' ').lower()}"
                f"{', key level (prior / overnight / weekly / VWAP)' if a.location_mode == 'ANY' else ''}; "
                "a close beyond 0.886 invalidates",
            },
            {
                "key": "PATH",
                "on": a.path_filter,
                "rule": f"Asia range + daily ATR(20) zones; no trade with the move at/beyond {a.path_block_zone}",
            },
            {
                "key": "CONFIRMATION",
                "on": True,
                "rule": "5-minute absorption / delta flip / stacked imbalance candle, "
                f"entry pullback ≤ {a.confirm_max_age_min} min"
                f"{' (real delta only)' if a.require_real_delta else ''}; stop beyond the absorption zone",
            },
        ],
        "casper": casper_rules(r.order_flow_cfg.casper),  # D108: refinement layer list (each a switch)
        "sizes": size_rules(r.order_flow_cfg),
    }


def _eval_row(row: Any, on: bool) -> dict[str, Any] | None:
    """The Medium / Fast row (evaluations only); on = the size really in use. None = the plan has no such row."""
    if row is None:
        return None
    return {
        "on": on,
        "contracts": row.contracts,
        "max_loss_usd": _s(row.max_loss_usd),
        "a_plus_max_loss_usd": _s(row.a_plus_max_loss_usd),
    }


def size_rules(c: Any) -> dict[str, Any]:
    """D253: the most a trade may be, from the plan file. Every account check can only lower it."""
    ap = c.a_plus
    return {
        "contracts": c.contracts,
        "max_loss_usd": _s(c.max_loss_usd),
        "a_plus": {"contracts": ap.contracts, "max_loss_usd": _s(ap.max_loss_usd)} if ap.enabled else None,
        "london": {"symbols": c.london_symbols, "window": list(c.london.window)}
        if c.london_on
        else None,
        "medium": _eval_row(c.medium, c.medium_active),  # D266
        "fast": _eval_row(c.fast, c.fast_active),
        "loss_step_usd": _s(c.loss_step_usd),
        "stop_cushion_usd": _s(c.stop_cushion_usd),
    }


def ta_advisor_view(request: Request, db: Session, symbol: str) -> dict[str, Any]:
    """D109: the TradingAgents advisor toggle + today's stored advice for this market (advisory label)."""
    from app.bias import of_advisor as OFA
    from app.clock import session_date

    r = request.app.state.rules.rules
    cfg = r.strategy.order_flow_cfg
    today = session_date(request.app.state.clock.now())
    return {
        "enabled": cfg.ta_advisor,
        "setting": "strategy.order_flow_cfg.ta_advisor",
        "blocks": cfg.ta_advisor_blocks,
        "at": OFA.advisor_at(r),
        "advisory": True,
        "session": today.isoformat(),
        "advice": OFA.advice(db, symbol, today) if cfg.ta_advisor else None,
    }


def _skips(db: Session, symbol: str, day: date | None) -> list[dict[str, Any]]:
    """D101: Order Flow alerts the engine refused (audit `order_flow.skip`) for this ET day, newest first."""
    if day is None:
        return []
    rows = db.execute(
        select(AuditLog)
        .where(AuditLog.action == "order_flow.skip", AuditLog.entity == f"{symbol}-OF-{day.isoformat()}")
        .order_by(AuditLog.id.desc())
        .limit(50)
    ).scalars()
    out = []
    for a in rows:
        p = a.payload or {}
        code = str(p.get("code") or "")
        out.append(
            {
                "time_ms": p.get("bar_time_ms"),
                "direction": p.get("direction"),
                "code": code,
                "layer": p.get("layer") or "PLAN",
                "label": SKIP_LABELS.get(code, code),
                "detail": p.get("detail"),
                "ar": {k: p.get(k) for k in AR_KEYS},
            }
        )
    return out


def _bars_in(rows: list[Bar]) -> list[FP.BarIn]:
    return [FP.BarIn(int(_utc(b.close_time).timestamp() * 1000) - 60_000, b.o, b.h, b.l, b.c, b.v) for b in rows]


def _real_bars(db: Session, symbol: str, since: datetime, until: datetime) -> dict[int, tuple[Event, dict[str, Any]]]:
    """D253: bar open time → newest stored FOOTPRINT message of that 5-minute bar."""
    out: dict[int, tuple[Event, dict[str, Any]]] = {}
    for e in db.execute(
        select(Event)
        .where(Event.symbol == symbol, Event.event == "FOOTPRINT", Event.bar_time >= since, Event.bar_time <= until)
        .order_by(Event.bar_time, Event.id)
    ).scalars():
        f = e.payload.get("footprint")
        if f and e.payload.get("price"):
            out[int(f["open_ms"])] = (e, f)
    return out


def _real_bar_in(e: Event, f: dict[str, Any]) -> FP.BarIn:
    p, lo, step = e.payload["price"], Decimal(str(f["lo"])), Decimal(str(f["row"]))
    ticks = tuple(
        FP.TickLevel(lo + i * step, Decimal(sell), Decimal(buy))
        for i, (buy, sell) in enumerate(zip(f["buy"], f["sell"], strict=True))
        if buy or sell
    )
    o, h, low, c = (Decimal(str(p[k])) for k in ("o", "h", "l", "c"))
    return FP.BarIn(int(f["open_ms"]), o, h, low, c, Decimal(str(p["v"])), ticks)


def _five_min(rows: list[FP.BarIn]) -> dict[int, FP.BarIn]:
    """1-minute bars joined into 5-minute bars (used only to fill gaps between real footprint bars)."""
    out: dict[int, FP.BarIn] = {}
    for b in rows:
        k = b.time_ms // FP_MS * FP_MS
        a = out.get(k)
        out[k] = (
            FP.BarIn(k, b.o, b.h, b.l, b.c, b.v)
            if a is None
            else FP.BarIn(k, a.o, max(a.h, b.h), min(a.l, b.l), b.c, a.v + b.v)
        )
    return out


@router.get("/orderflow")
def orderflow(
    request: Request,
    symbol: str = Query("MNQ"),
    session: date | None = Query(None),
    _: Principal = Depends(current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if symbol not in SYMBOLS:
        raise HTTPException(422, f"symbol must be one of {', '.join(SYMBOLS)}")
    tick = request.app.state.rules.rules.instrument(symbol).tick
    row = tick * ROW_TICKS[symbol]
    now = _utc(request.app.state.clock.now())
    if session is not None:
        until = datetime(session.year, session.month, session.day, 17, 0, tzinfo=ET) + timedelta(minutes=1)
    else:
        newest = [
            db.execute(x.limit(1)).scalar()
            for x in (
                select(Bar.close_time).where(Bar.symbol == symbol, Bar.tf == "1").order_by(Bar.close_time.desc()),
                select(Event.bar_time)
                .where(Event.symbol == symbol, Event.event == "FOOTPRINT")
                .order_by(Event.bar_time.desc()),
            )
        ]
        until = max((_utc(x) for x in newest if x is not None), default=now)
    since = until - LOOKBACK
    by: dict[date, list[FP.BarIn]] = defaultdict(list)
    q = select(Bar).where(Bar.symbol == symbol, Bar.tf == "1", Bar.close_time <= until, Bar.close_time >= since)
    for b in db.execute(q.order_by(Bar.close_time)).scalars():
        by[session_of(b.close_time)].extend(_bars_in([b]))
    real_by: dict[date, dict[int, tuple[Event, dict[str, Any]]]] = defaultdict(dict)
    for ms, ef in _real_bars(db, symbol, since, until).items():
        real_by[session_of(datetime.fromtimestamp((ms + FP_MS) / 1000, tz=UTC))][ms] = ef
    days = sorted(set(by) | set(real_by))

    def bars_of(day: date) -> tuple[list[FP.BarIn], Decimal, int]:
        """The session's bars, their row height and the bar length in minutes."""
        real = real_by.get(day)
        if not real:
            return by[day], row, 1
        merged = _five_min(by.get(day, [])) | {ms: _real_bar_in(e, f) for ms, (e, f) in real.items()}
        # a very tall bar arrives with joined rows: use its row height, never split real volume over finer rows
        return [merged[k] for k in sorted(merged)], max(row, *(Decimal(str(f["row"])) for _, f in real.values())), 5

    base: dict[str, Any] = {
        "symbol": symbol,
        "symbols": list(SYMBOLS),
        "source": "estimated",
        "estimated": True,
        "note": NOTE,
        "method": "volume spread evenly over the bar's price rows; buy share = close location in the bar's range "
        "(tick rule vs previous close when high = low)",
        "tick": str(tick),
        "row_size": str(row),
        "sessions": [d.isoformat() for d in days],
        "ar": ar_rules(request.app.state.rules.rules),
    }
    base["ta_advisor"] = ta_advisor_view(request, db, symbol)
    cur = session if session is not None else (days[-1] if days else None)
    base["skips"] = _skips(db, symbol, cur)
    if cur is None or cur not in days:
        return base | {
            "session": cur.isoformat() if cur else None,
            "bars": [],
            "profile": None,
            "prior": None,
            "round_levels": [],
            "signals": [],
            "tf_min": 1,
            "real": None,
        }
    prev_days = [d for d in days if d < cur]
    prior = None
    if prev_days:
        pbars, prow, _tf = bars_of(prev_days[-1])
        prior = FP.volume_profile(FP.footprint(pbars, prow), prow)
    bars, row, tf_min = bars_of(cur)
    fp = FP.footprint(bars, row)
    prof = FP.volume_profile(fp, row)
    lo, hi = min(b.l for b in bars), max(b.h for b in bars)
    t0 = datetime.fromtimestamp(bars[0].time_ms / 1000, tz=UTC)
    t1 = datetime.fromtimestamp(bars[-1].time_ms / 1000, tz=UTC) + timedelta(minutes=tf_min)
    evs = db.execute(
        select(Event)
        .where(
            Event.symbol == symbol,
            Event.event == "ORDER_FLOW",
            Event.bar_time >= t0,
            Event.bar_time <= t1,
        )
        .order_by(Event.bar_time)
    ).scalars()
    signals = []
    for e in evs:
        of = e.payload.get("order_flow") or {}
        kind = str(of.get("kind") or "")
        signals.append(
            {
                "time_ms": int(_utc(e.bar_time).timestamp() * 1000),
                "kind": kind,
                "label": LABELS.get(kind, kind),
                "direction": e.direction,
                "ar": {k: of.get(k) for k in AR_KEYS},  # D101 layers as the indicator sent them
            }
        )
    n_real = sum(b.source == "tick" for b in fp)
    all_real = n_real == len(fp)
    info = None
    if n_real:
        e, f = real_by[cur][max(real_by[cur])]
        at = _utc(e.bar_time)
        info = {
            "bars": n_real,
            "total": len(fp),
            "last_ms": int(at.timestamp() * 1000),
            "closed": bool(f["closed"]),
            "live": (now - at).total_seconds() <= LIVE_AFTER_S,
        }
    return base | {
        "source": "tick" if all_real else "mixed" if n_real else "estimated",
        "estimated": not all_real,
        "note": NOTE_REAL
        if all_real
        else f"REAL footprint on {n_real} of {len(fp)} bars, the rest ESTIMATED"
        if n_real
        else NOTE,
        "row_size": str(row),
        "tf_min": tf_min,
        "real": info,
        "session": cur.isoformat(),
        "bars": [
            {
                "time_ms": b.time_ms,
                "o": str(b.o),
                "h": str(b.h),
                "l": str(b.l),
                "c": str(b.c),
                "v": str(b.v),
                "delta": str(b.delta),
                "cvd": str(b.cvd),
                "zone": FP.zone(b.c, prior),
                "source": b.source,
                "levels": [{"p": str(x.price), "bid": str(x.bid), "ask": str(x.ask)} for x in b.levels],
            }
            for b in fp
        ],
        "profile": _profile(prof),
        "prior": None if prior is None else {"session": prev_days[-1].isoformat(), **_profile(prior), "rows": []},
        "round_levels": [str(x) for x in FP.round_levels(lo, hi, ROUND_STEP[symbol])],
        "signals": signals,
    }
