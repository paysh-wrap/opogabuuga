"""Order Flow Lab (D253): what the winners and the losers have in common, and how other exits would have done on the
SAME signals. PURE except `load`. Read-only: it never changes a rule; a finding becomes a proposal the owner decides on.

Every stored Order Flow signal (taken, or skipped by a gate) is followed on the recorded 1-minute bars with the same
break-even / 5-minute trail code the app trades with (engine/order_flow.trail_stop). Inside a minute the stop counts
before a target. No finding is made on fewer than min_trades results from min_sessions sessions."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import combinations
from typing import Any

from app.clock import ET, session_date
from app.engine import order_flow as OF
from app.engine.trade_plan import Direction

ZERO = Decimal(0)


@dataclass(frozen=True)
class ExitPlan:
    name: str
    be_after_r: Decimal
    rr: Decimal
    half_at_r: Decimal | None = None  # half off here, the rest to rr


@dataclass(frozen=True)
class MinuteBar:
    close_time: datetime
    h: Decimal
    l: Decimal  # noqa: E741
    c: Decimal


@dataclass(frozen=True)
class Row:
    """One followed signal. `r` = net R per exit plan name."""

    session: str
    taken: bool
    skip: str | None
    tags: dict[str, str]
    r: dict[str, Decimal]
    his: dict[str, Decimal] = field(default_factory=dict)  # D256 net R with his own exits, where the data exists


NOW = "Now (as traded)"


def exit_plans(be: Decimal, rr: Decimal) -> list[ExitPlan]:
    """The live exits first, then the alternatives that are only measured."""
    d = Decimal
    return [
        ExitPlan(NOW, be, rr),
        ExitPlan("Half off at 1.5R", be, rr, d("1.5")),
        ExitPlan("Half off at 1R", be, rr, d(1)),
        ExitPlan("Break-even at 1R", d(1), rr),
        ExitPlan("Target 3R", be, d(3)),
        ExitPlan("Target 1R", be, d(1)),  # D255: his own target on a funded account
        ExitPlan("No break-even, no trail", d(1000), rr),  # D255: 1000R is never reached, so the stop never moves
    ]


def follow(
    bars: Iterable[MinuteBar],
    direction: Direction,
    entry: Decimal,
    stop: Decimal,
    p: ExitPlan,
    *,
    tick: Decimal,
    fee_cover: int,
    flat_at: datetime,
    candle_min: int = 5,
    be: Callable[[datetime], Decimal] | None = None,
    trail: Callable[[datetime], tuple[Decimal, Decimal] | None] | None = None,
) -> Decimal | None:
    """Gross R of one signal; None while the recorded bars do not reach an exit. D256, measured only: `be` replaces the
    plan's break-even distance at a minute, `trail` the (high, low) the stop follows when a candle closes."""
    s, risk = direction.sign, abs(entry - stop)
    if risk <= 0:
        return None
    tp, half = entry + s * p.rr * risk, None if p.half_at_r is None else entry + s * p.half_at_r * risk
    best, cur, banked = entry, stop, None
    hi: Decimal | None = None
    lo: Decimal | None = None
    candle: tuple[Decimal, Decimal] | None = None

    def done(px: Decimal) -> Decimal:
        rest = (px - entry) * s / risk
        return rest if banked is None else (banked + rest) / 2

    for b in bars:
        far, near = (b.h, b.l) if s > 0 else (b.l, b.h)
        if (near - cur) * s <= 0:
            return done(cur)
        if half is not None and banked is None and (far - half) * s >= 0:
            banked = p.half_at_r
        if (far - tp) * s >= 0:
            return done(tp)
        if b.close_time >= flat_at:
            return done(b.c)
        best = max(best, far) if s > 0 else min(best, far)
        hi, lo = b.h if hi is None else max(hi, b.h), b.l if lo is None else min(lo, b.l)
        if b.close_time.minute % candle_min == 0:
            candle, hi, lo = (hi, lo) if trail is None else trail(b.close_time), None, None
        be_r = p.be_after_r if be is None else be(b.close_time)
        cur = OF.trail_stop(direction, entry, risk, cur, best, candle, be_r, fee_cover, tick, b.c)
    return None


def mean_se(xs: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    n = len(xs)
    if n == 0:
        return ZERO, ZERO
    m = sum(xs, ZERO) / n
    if n == 1:
        return m, ZERO
    return m, (sum(((x - m) ** 2 for x in xs), ZERO) / (n - 1) / n).sqrt()


def stats(xs: Sequence[Decimal]) -> dict[str, Any]:
    m, se = mean_se(xs)
    return {
        "trades": len(xs),
        "wins": sum(1 for x in xs if x > 0),
        "avg_r": str(round(m, 2)),
        "se_r": str(round(se, 2)),
        "total_r": str(round(sum(xs, ZERO), 2)),
    }


def footprint_tags(direction: str, buy: Sequence[int], sell: Sequence[int]) -> dict[str, str]:
    """D255: his footprint reading of the closed confirmation candle, from the REAL volume per price (low row first).
    LONG: the most volume sits in the lowest third (SHORT: highest third), and the net delta is against the trade
    (the trapped side attacked). Nothing after the confirmation candle is used."""
    vol = [b + x for b, x in zip(buy, sell, strict=True)]
    total = sum(vol)
    if total <= 0:
        return {}
    if direction == "SHORT":
        vol.reverse()
    delta = sum(buy) - sum(sell)
    trapped = delta < 0 if direction == "LONG" else delta > 0
    at_edge = vol.index(max(vol)) * 3 < len(vol)
    share = Decimal(abs(delta)) * 100 / total
    return {
        "Real footprint: most volume": "at the extreme" if at_edge else "not at the extreme",
        "Real footprint: trapped side": "attacked" if trapped else "did not attack",
        "Real footprint: net delta": "under 5%" if share < 5 else "5-15%" if share < 15 else "over 15%",
    }


# D255 credited this limit to Creamer; D256 found it in none of the five main videos: UNSOURCED, a label only
LOW_PARTICIPATION = 20_000


def participation(buy: Sequence[int], sell: Sequence[int]) -> str:
    return "20,000 or more" if sum(buy) + sum(sell) >= LOW_PARTICIPATION else "under 20,000"


def teacher_rules(direction: str, ar: dict[str, Any], at: datetime, tags: dict[str, str]) -> str:
    """D255: how many of Creamer's five conditions a signal met (docs/results/ar_model_v2/CREAMER_CHECK.md): 1h structure
    with the trade and 4h not against it | fib 0.705-0.886 | outside value | first 90 minutes of New York | real
    absorption. Unknown = not met. A label for the Lab only: it never blocks or sizes a trade."""
    long = direction == "LONG"
    with_, against = ("BULL", "BEAR") if long else ("BEAR", "BULL")
    fib = ar.get("fib")
    minute = at.hour * 60 + at.minute
    met = (
        ar.get("htf_1h") == with_ and ar.get("htf_4h") not in (against, None),
        fib is not None and Decimal("0.705") <= Decimal(str(fib)) <= Decimal("0.886"),
        ar.get("value_side") == ("BELOW_VAL" if long else "ABOVE_VAH"),
        570 <= minute < 660,
        tags.get("Real footprint: most volume") == "at the extreme"
        and tags.get("Real footprint: trapped side") == "attacked",
    )
    n = sum(met)
    return "0-1 of 5" if n < 2 else "4-5 of 5" if n > 3 else f"{n} of 5"


def groups(rows: Sequence[Row], key: Callable[[Row], Iterable[tuple[str, str]]]) -> dict[tuple[str, str], list[Row]]:
    out: dict[tuple[str, str], list[Row]] = {}
    for x in rows:
        for k in key(x):
            out.setdefault(k, []).append(x)
    return out


def enough(rows: Sequence[Row], min_trades: int, min_sessions: int) -> bool:
    return len(rows) >= min_trades and len({x.session for x in rows}) >= min_sessions


SURE, SURE_PAIR = Decimal(2), Decimal(3)  # standard errors from zero; pairs are many, so they must be clearer


def verdict(what: str, m: Decimal, se: Decimal, n: int, sure: Decimal) -> list[str]:
    if m + sure * se < 0:
        return [f"Order Flow: {what} loses ({round(m, 2)}R a trade over {n} trades). Stop trading it?"]
    if m - sure * se > 0:
        return [f"Order Flow: {what} wins ({round(m, 2)}R a trade over {n} trades). Look for more of it?"]
    return []


def finding_key(text: str) -> str:
    """The finding without its numbers, so one pattern alerts once and not again every night."""
    return re.sub(r"-?\d+\.\d+R|over \d+", "", text)


def analyse(rows: Sequence[Row], *, min_trades: int, min_sessions: int, min_gain: Decimal) -> dict[str, Any]:
    """Breakdown of the taken signals, the skipped ones per gate, the exits side by side, and findings."""
    rows = sorted(rows, key=lambda x: x.session)
    taken = [x for x in rows if x.taken]
    finds: list[str] = []
    parts = []
    for (dim, val), g in sorted(groups(taken, lambda x: x.tags.items()).items()):
        xs = [x.r[NOW] for x in g]
        m, se = mean_se(xs)
        parts.append({"group": dim, "value": val, **stats(xs)})
        if enough(g, min_trades, min_sessions) and len(g) < len(taken):
            finds += verdict(f"{dim} = {val}", m, se, len(g), SURE)
    pairs = groups(taken, lambda x: ((f"{a} = {u}", f"{b} = {v}") for (a, u), (b, v) in combinations(sorted(x.tags.items()), 2)))
    for (a, b), g in sorted(pairs.items()):
        if enough(g, min_trades, min_sessions) and len(g) < len(taken):
            m, se = mean_se([x.r[NOW] for x in g])
            finds += verdict(f"{a} with {b}", m, se, len(g), SURE_PAIR)
    skipped = []
    for (_, val), g in sorted(groups([x for x in rows if not x.taken], lambda x: [("", x.skip or "?")]).items()):
        xs = [x.r[NOW] for x in g]
        m, se = mean_se(xs)
        skipped.append({"value": val, **stats(xs)})
        if enough(g, min_trades, min_sessions) and m - SURE * se > 0:
            finds.append(f"Order Flow: the {val} skip blocked winners ({round(m, 2)}R a trade over {len(g)}). Review it?")
    exits = []
    for name in taken[0].r if taken else ():
        xs = [x.r[name] for x in taken]
        exits.append({"value": name, **stats(xs)})
        cut = len(taken) * 3 // 4  # must win on the older signals AND on the newest quarter
        gain = [x.r[name] - x.r[NOW] for x in taken]
        m, se = mean_se(gain)
        if (
            name != NOW
            and enough(taken, min_trades, min_sessions)
            and m >= min_gain
            and m - SURE * se > 0
            and mean_se(gain[:cut])[0] > 0
            and mean_se(gain[cut:])[0] > 0
        ):
            finds.append(f"Order Flow exits: '{name}' made {round(m, 2)}R a trade more over {len(gain)} trades. Switch?")
    his = []  # D256: each of his exits beside the live one, on exactly the same signals
    for name in dict.fromkeys(k for x in taken for k in x.his):
        same = [x for x in taken if name in x.his]
        his.append({"group": name, "value": "his exit", **stats([x.his[name] for x in same])})
        his.append({"group": name, "value": "as traded, same signals", **stats([x.r[NOW] for x in same])})
    return {
        "his_exits": his,
        "signals": len(rows),
        "taken": len(taken),
        "sessions": len({x.session for x in taken}),
        "need": {"trades": min_trades, "sessions": min_sessions},
        "breakdown": parts,
        "skipped": skipped,
        "exits": exits,
        "findings": finds,
    }


def report(s: Any, r: Any, now: datetime) -> dict[str, Any]:
    si = r.self_improvement
    return analyse(
        load(s, r, now),
        min_trades=si.shadow_min_trades,
        min_sessions=si.shadow_min_sessions,
        min_gain=si.min_improvement_r,
    )


def _confirmation(s: Any, symbol: str, confirm_ms: Any) -> dict[str, Any] | None:
    """The stored REAL footprint of the closed 5-minute candle that ended at confirm_ms, or None."""
    from app.lab.creamer import footprint_of

    return footprint_of(s, symbol, int(confirm_ms) - 300_000) if confirm_ms else None


def load(s: Any, r: Any, now: datetime, days: int = 90) -> list[Row]:
    """Stored Order Flow signals followed on the recorded 1-minute bars. A signal without an outcome yet is left out."""
    from sqlalchemy import select

    from app.engine.trade_plan import fee_cover_ticks
    from app.lab import creamer as CR
    from app.models import Bar, Signal, TradePlanRow

    cfg = r.strategy.order_flow_cfg
    plans = exit_plans(cfg.ar.be_after_r, cfg.rr)
    fh, fm = (int(x) for x in cfg.flat_at.split(":"))
    out: list[Row] = []
    q = (
        select(Signal, TradePlanRow)
        .join(TradePlanRow, TradePlanRow.signal_id == Signal.id)
        .where(TradePlanRow.mode == "ORDER_FLOW", Signal.bar_time >= now - timedelta(days=days))
        .order_by(Signal.bar_time)
    )
    for sig, p in s.execute(q).all():
        at = sig.bar_time.astimezone(ET)
        flat = at.replace(hour=fh, minute=fm, second=0, microsecond=0)
        if at >= flat or p.risk_pts <= 0:
            continue
        inst = r.instrument(sig.symbol)
        bars = [
            MinuteBar(t, h, lo, c)
            for t, h, lo, c in s.execute(
                select(Bar.close_time, Bar.h, Bar.l, Bar.c)
                .where(Bar.symbol == sig.symbol, Bar.tf == "1", Bar.close_time > sig.bar_time, Bar.close_time <= flat)
                .order_by(Bar.close_time)
            ).all()
        ]
        slip = inst.slippage_ticks or r.trade_plan.slippage_ticks
        cost = (inst.fee_rt + 2 * slip * inst.tick_value) / (p.risk_pts / inst.tick * inst.tick_value)
        res: dict[str, Decimal] = {}
        for x in plans:
            g = follow(
                bars, Direction(p.direction), p.entry, p.stop, x, tick=inst.tick,
                fee_cover=fee_cover_ticks(inst.fee_rt, inst.tick_value), flat_at=flat, candle_min=cfg.ar.trail_candle_min,
            )  # fmt: skip
            if g is not None:
                res[x.name] = g - cost
        if len(res) < len(plans):
            continue
        f = sig.features or {}
        ar = f.get("ar") or {}
        fp = _confirmation(s, sig.symbol, ar.get("confirm_time"))
        real = footprint_tags(p.direction, fp["buy"], fp["sell"]) if fp else {}
        if fp and sig.symbol == "MNQ":
            real["Real footprint: contracts in 5 minutes"] = participation(fp["buy"], fp["sell"])
        long = p.direction == "LONG"
        settled = now - flat > timedelta(days=2)
        real.update(CR.value_tag(s, sig.symbol, sig.bar_time, long, inst.tick, settled))
        real.update(CR.gamma_tag(s, sig.symbol, sig.bar_time, p.entry))
        # a delta flip follows the absorption: the trapped side sits in the candle before the confirmation
        trap = fp
        if f.get("kind") == "DELTA_DIVERGENCE" and ar.get("confirm_time"):
            trap = _confirmation(s, sig.symbol, int(ar["confirm_time"]) - 300_000)
        side = CR.trapped_poc(trap, long) if trap else None
        if side:
            real["Real footprint: point of control"] = side
        his = {} if sig.status == "SKIP" else CR.his_exits(
            s, cfg, sig.id, sig.symbol, sig.bar_time, flat, Direction(p.direction), p.entry, p.stop, inst.tick,
            fee_cover_ticks(inst.fee_rt, inst.tick_value), settled,
        )  # fmt: skip
        out.append(
            Row(
                session=session_date(sig.bar_time).isoformat(),
                taken=sig.status != "SKIP",
                skip=sig.skip_reason,
                tags={
                    "Market": sig.symbol,
                    "Side": p.direction,
                    "Signal": str(f.get("kind")),
                    "Grade": str(f.get("of_grade") or "STANDARD"),
                    "Session": str(f.get("of_session") or "DAY"),
                    "Hour (ET)": f"{at.hour:02d}",
                    "4-hour trend": str(ar.get("htf_4h") or "not sent"),
                    "Environment": str(ar.get("env") or "not sent"),
                    "Creamer's rules met": teacher_rules(p.direction, ar, at, real),
                    **real,
                },
                r=res,
                his={k: v - cost for k, v in his.items()},
            )
        )
    return out
