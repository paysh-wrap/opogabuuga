"""D256 Creamer's own exits, value migration, gamma levels, trapped-side POC and stacked imbalances, MEASURED ONLY
(docs/results/ar_model_v2/CREAMER_FULL.md).

Read-only research for the Order Flow Lab: nothing here opens, blocks, sizes or changes a trade, and no trading code
imports it. Every label uses only bars closed before the signal. Numbers he never states are OURS and marked so."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_DOWN, Decimal
from typing import Any
from weakref import WeakKeyDictionary

from app.clock import ET, session_date
from app.engine.trade_plan import Direction

M5 = timedelta(minutes=5)
RTH_OPEN, RTH_CLOSE = time(9, 30), time(16, 0)
IMBALANCE, STACK = 4, 3  # 400 % diagonal, three rows in a row (his course)
STRONG_CLOSE = Decimal("0.75")  # OURS: "strong close" = the outer quarter of the candle
BE_POINTS = {"MNQ": Decimal(25), "MGC": Decimal(5)}  # his 25 NQ points (course 3:36:50); the gold number is OURS
WALL_PTS = Decimal(20)  # his video gsRDKji_1yU: one QQQ strike is a zone of about 40 NQ points, 20 to each side
LEVEL_MIN_R = Decimal(1)  # OURS: a level closer than 1R is no target
PORTION = 400  # footprint candles read per call: the Lab shares a small PC with the live app
MIN_RTH_BARS = 300  # of 390 minutes; fewer = holiday or missing data, no profile

BE_CANDLE = "Break-even at the previous 5m candle"
BE_25 = "Break-even at +25 points (gold +5)"
TRAIL_POC = "Trail behind the 5m point of control"
AT_LEVEL = "Target at the next key level"


@dataclass(frozen=True)
class Candle:
    close_time: datetime
    o: Decimal
    h: Decimal
    l: Decimal  # noqa: E741
    c: Decimal
    v: Decimal


@dataclass(frozen=True)
class Session:
    """One finished New York session: range and value area (70 % of the volume)."""

    low: Decimal
    high: Decimal
    val: Decimal
    poc: Decimal
    vah: Decimal


def session_profile(bars: Sequence[Candle], row: Decimal) -> Session | None:
    """Each minute's volume is spread evenly over the price rows it traded through."""
    vol: dict[int, float] = {}
    for b in bars:
        lo, hi = int(b.l // row), int(b.h // row)
        per = float(b.v) / (hi - lo + 1)
        for k in range(lo, hi + 1):
            vol[k] = vol.get(k, 0.0) + per
    total = sum(vol.values())
    if total <= 0:
        return None
    poc = a = z = max(vol, key=lambda k: (vol[k], -k))
    acc, first, last = vol[poc], min(vol), max(vol)
    while acc < total * 0.7 and (a > first or z < last):
        up = vol.get(z + 1, 0.0) if z < last else -1.0
        dn = vol.get(a - 1, 0.0) if a > first else -1.0
        if up >= dn:
            z, acc = z + 1, acc + up
        else:
            a, acc = a - 1, acc + dn
    return Session(min(b.l for b in bars), max(b.h for b in bars), a * row, poc * row + row / 2, (z + 1) * row)


def migration(old: Session, new: Session, long: bool) -> str:
    """Did value move with the trade between the two prior New York sessions? Both edges must move."""
    if old.val < new.val and old.vah < new.vah:
        return "with the trade" if long else "against the trade"
    if old.val > new.val and old.vah > new.vah:
        return "against the trade" if long else "with the trade"
    return "sideways"


def parse_gamma(d: dict[str, Any], day: date) -> dict[str, str]:
    """The levels of one snapshot. ValueError unless it is QQQ, complete, and was taken before `day` began (New York):
    a later one would be hindsight."""
    taken = datetime.fromisoformat(str(d["snapshot_as_of"]["captured_at"])[:19]).replace(tzinfo=UTC)
    if d["symbol"] != "QQQ" or not day - timedelta(days=5) <= taken.astimezone(ET).date() < day:
        raise ValueError(f"snapshot of {d['symbol']} taken {taken.isoformat()} is not usable for {day}")
    x = d["exposure"]
    out = {"price": d["price"]["last"], "flip": x["gamma_flip"], "call": x["call_wall"], "put": x["put_wall"]}
    if any(v is None or not Decimal(str(v)) > 0 for v in out.values()):
        raise ValueError(f"incomplete gamma levels: {out}")
    at = datetime.fromisoformat(str(d["price"]["last_update"])[:19]).replace(tzinfo=UTC)
    return {**{k: str(v) for k, v in out.items()}, "price_at": at.isoformat()}


def gamma_tags(levels: dict[str, str], nq: Decimal, entry: Decimal) -> dict[str, str]:
    """Labels from the previous day's QQQ levels. nq = the future's price at the time of the QQQ price."""
    ratio = nq / Decimal(levels["price"])
    near = [n for n in ("call", "put") if abs(Decimal(levels[n]) * ratio - entry) <= WALL_PTS]
    return {
        "Gamma, day before": "above the flip" if entry > Decimal(levels["flip"]) * ratio else "below the flip",
        "Gamma wall, day before": f"at the {near[0]} wall" if near else "no wall near",
    }


def poc_row(fp: dict[str, Any]) -> tuple[int, Decimal, Decimal] | None:
    """(index, low edge, high edge) of the row with the most volume; tie = the lower row."""
    vol = [b + x for b, x in zip(fp["buy"], fp["sell"], strict=True)]
    if sum(vol) <= 0:
        return None
    i = vol.index(max(vol))
    row, lo = Decimal(str(fp["row"])), Decimal(str(fp["lo"]))
    return i, lo + i * row, lo + (i + 1) * row


def trapped_poc(fp: dict[str, Any], long: bool) -> str | None:
    """His absorption candle: the point of control sits in the wick, and on the side that was trapped (long: sellers
    hitting the bid, short: buyers lifting the ask). None = no candle prices or no volume."""
    price, at = fp.get("price"), poc_row(fp)
    if not price or at is None:
        return None
    i, lo, hi = at
    o, c = Decimal(str(price["o"])), Decimal(str(price["c"]))
    mid = (lo + hi) / 2
    if not (mid < min(o, c) if long else mid > max(o, c)):
        return "not in the wick"
    mine, other = (fp["sell"][i], fp["buy"][i]) if long else (fp["buy"][i], fp["sell"][i])
    return "in the wick, trapped side" if mine > other else "in the wick, other side"


def candle_break(before: Sequence[Candle], bars: Sequence[Candle], long: bool) -> datetime | None:
    """First minute after the entry that takes out the high (long) / low (short) of the last CLOSED 5-minute candle.
    `before` = the minutes up to the entry, from the start of a 5-minute candle on."""
    prev: tuple[Decimal, Decimal] | None = None
    hi: Decimal | None = None
    lo: Decimal | None = None
    n = len(before)
    for k, b in enumerate([*before, *bars]):
        if k >= n and prev is not None and (b.h > prev[0] if long else b.l < prev[1]):
            return b.close_time
        hi, lo = b.h if hi is None else max(hi, b.h), b.l if lo is None else min(lo, b.l)
        if b.close_time.minute % 5 == 0:
            prev, hi, lo = (hi, lo), None, None
    return None


def next_level(levels: Sequence[Decimal], entry: Decimal, risk: Decimal, long: bool) -> Decimal | None:
    """R distance of the nearest level that is at least LEVEL_MIN_R away in the direction of the trade."""
    far = [(x - entry if long else entry - x) / risk for x in levels]
    ok = [x for x in far if x >= LEVEL_MIN_R]
    return min(ok).quantize(Decimal("0.000001"), rounding=ROUND_DOWN) if ok else None


@dataclass(frozen=True)
class Stack:
    long: bool
    rows: int
    lo: Decimal
    hi: Decimal
    candle: Candle


def find_stack(fp: dict[str, Any], price: dict[str, Any], row: Decimal) -> Stack | None:
    """The longest stacked imbalance of one CLOSED real footprint candle that closed strongly in the same direction.
    Diagonal: buyers at a row against sellers one row lower. A candle with joined rows is not comparable: None."""
    if Decimal(str(fp["row"])) != row:
        return None
    o, h, l, c = (Decimal(str(price[k])) for k in "ohlc")  # noqa: E741
    if h <= l or c == o:
        return None
    long = c > o
    if (c - l if long else h - c) / (h - l) < STRONG_CLOSE:
        return None
    buy, sell = fp["buy"], fp["sell"]
    best = (0, 0)  # rows, last row
    run = 0
    for i in range(len(buy)):
        if long:
            hit = i > 0 and buy[i] >= IMBALANCE * max(sell[i - 1], 1)
        else:
            hit = i + 1 < len(sell) and sell[i] >= IMBALANCE * max(buy[i + 1], 1)
        run = run + 1 if hit else 0
        best = max(best, (run, i))
    if best[0] < STACK:
        return None
    base = Decimal(str(fp["lo"]))
    end = datetime.fromtimestamp(int(fp["open_ms"]) / 1000, tz=UTC) + M5
    first = best[1] - best[0] + 1
    return Stack(long, best[0], base + first * row, base + (best[1] + 1) * row, Candle(end, o, h, l, c, Decimal(0)))


def pullback(st: Stack, bars: Sequence[Candle], stop: Decimal) -> tuple[datetime, Decimal] | None:
    """Entry of the second candle: price comes back into the stack, the other side fails, and the first finished minute
    that turns back is the entry. Through the stop first, or no return within the next 5 minutes = no trade."""
    touched = False
    for b in bars:
        if b.close_time <= st.candle.close_time:
            continue
        if b.close_time > st.candle.close_time + M5 or (b.l <= stop if st.long else b.h >= stop):
            return None
        touched = touched or (b.l <= st.hi if st.long else b.h >= st.lo)
        if touched and (b.c > b.o if st.long else b.c < b.o):
            return b.close_time, b.c
    return None


# ---------- reading the stored bars ----------

# Facts about finished candles do not change: kept per database so the Lab page never recomputes months of bars
_seen: WeakKeyDictionary[Any, dict[Any, Any]] = WeakKeyDictionary()


def _memo(s: Any) -> dict[Any, Any]:
    return _seen.setdefault(s.get_bind(), {})


def _bars(s: Any, symbol: str, after: datetime, until: datetime) -> list[Candle]:
    from sqlalchemy import select

    from app.models import Bar

    q = (
        select(Bar.close_time, Bar.o, Bar.h, Bar.l, Bar.c, Bar.v)
        .where(Bar.symbol == symbol, Bar.tf == "1", Bar.close_time > after, Bar.close_time <= until)
        .order_by(Bar.close_time)
    )
    return [Candle(*x) for x in s.execute(q).all()]


def _et(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=ET).astimezone(UTC)


def prior_sessions(s: Any, symbol: str, day: date, row: Decimal, n: int, settled: bool) -> list[Session]:
    """The last n complete New York sessions before `day`, newest first. settled = missing bars will
    not arrive any more."""
    memo = _memo(s)
    out: list[Session] = []
    for back in range(1, 11):
        d = day - timedelta(days=back)
        key = ("session", symbol, d)
        if key not in memo:
            bars = _bars(s, symbol, _et(d, RTH_OPEN), _et(d, RTH_CLOSE)) if d.weekday() < 5 else []
            found = session_profile(bars, row) if len(bars) >= MIN_RTH_BARS else None
            if found is None and not settled:
                continue  # not kept: missing bars may still be filled in
            memo[key] = found
        if memo[key] is None:
            continue
        out.append(memo[key])
        if len(out) == n:
            break
    return out


def value_tag(s: Any, symbol: str, at: datetime, long: bool, tick: Decimal, settled: bool) -> dict[str, str]:
    """Value migration of the two prior New York sessions; left out when either is missing."""
    two = prior_sessions(s, symbol, at.astimezone(ET).date(), 4 * tick, 2, settled)
    return {"Value migration": migration(two[1], two[0], long)} if len(two) == 2 else {}


GAMMA_KEY, GAMMA_KEEP = "lab.gamma", 120  # sessions kept
# Public, no key, personal use allowed (flashalpha.com/terms): without a key it answers with the newest snapshot taken
# BEFORE today, so what is stored after the close is what was known before the open. Nothing about the user is sent.
GAMMA_URL = "https://lab.flashalpha.com/v1/stock/QQQ/summary"


async def fetch_gamma() -> dict[str, Any]:
    import httpx

    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(GAMMA_URL)
        r.raise_for_status()
        return dict(r.json())


async def store_gamma(s: Any, now: datetime) -> None:
    """Keep today's levels for the Lab (once a day, after the close)."""
    from app.automation import state as stt

    day = now.astimezone(ET).date()
    saved: dict[str, Any] = dict(stt.get_setting(s, GAMMA_KEY) or {})  # type: ignore[call-overload]
    if day.isoformat() in saved:
        return
    saved[day.isoformat()] = parse_gamma(await fetch_gamma(), day)
    stt.set_setting(s, GAMMA_KEY, {k: saved[k] for k in sorted(saved)[-GAMMA_KEEP:]}, now)


def gamma_tag(s: Any, symbol: str, at: datetime, entry: Decimal) -> dict[str, str]:
    """Gamma labels of one MNQ signal; left out without levels or without a futures price at the time of the QQQ one."""
    from app.automation import state as stt

    saved: Any = stt.get_setting(s, GAMMA_KEY) or {}
    levels = saved.get(at.astimezone(ET).date().isoformat())
    if symbol != "MNQ" or not levels:
        return {}
    then = datetime.fromisoformat(levels["price_at"])
    bars = _bars(s, symbol, then - timedelta(minutes=10), then + timedelta(seconds=59))
    return gamma_tags(levels, bars[-1].c, entry) if bars else {}


def footprint_of(s: Any, symbol: str, open_ms: int) -> dict[str, Any] | None:
    """The stored REAL footprint (with the candle's prices) of the closed 5-minute candle that opened at open_ms."""
    from sqlalchemy import select

    from app.models import Event

    start = datetime.fromtimestamp(open_ms / 1000, tz=UTC)
    q = select(Event.payload).where(
        Event.symbol == symbol, Event.event == "FOOTPRINT",
        Event.bar_time > start, Event.bar_time <= start + timedelta(minutes=6),
    )  # fmt: skip
    for p in s.execute(q).scalars():
        f = p.get("footprint")
        if f and f["closed"] and int(f["open_ms"]) == open_ms:
            return {**f, "price": p.get("price")}
    return None


def his_exits(
    s: Any, cfg: Any, sig_id: int, symbol: str, at: datetime, flat: datetime, direction: Direction,
    entry: Decimal, stop: Decimal, tick: Decimal, fee_cover: int, settled: bool,
) -> dict[str, Decimal]:  # fmt: skip
    """Gross R of one signal with each of his exits. Everything not named stays as traded (break-even, 5m trail, 2R).
    An exit whose data is missing is left out, so it is only ever compared on the signals that have it."""
    from app.lab import order_flow as OFL

    memo = _memo(s)
    be, rr = cfg.ar.be_after_r, cfg.rr
    key = ("exits", sig_id, be, rr, cfg.ar.trail_candle_min)
    if key in memo:
        return memo[key]  # type: ignore[no-any-return]
    long, risk = direction is Direction.LONG, abs(entry - stop)
    day = session_date(at)
    held = _bars(s, symbol, _et(day - timedelta(days=1), time(18, 0)), flat)
    before, bars = [b for b in held if b.close_time <= at], [b for b in held if b.close_time > at]
    minutes = [OFL.MinuteBar(b.close_time, b.h, b.l, b.c) for b in bars]

    def run(p: Any, **how: Any) -> Decimal | None:
        return OFL.follow(
            minutes, direction, entry, stop, p, tick=tick, fee_cover=fee_cover, flat_at=flat,
            candle_min=cfg.ar.trail_candle_min, **how,
        )  # fmt: skip

    out: dict[str, Decimal | None] = {}
    # the last closed 5m candle before the entry, and the part of the running one
    start = at - timedelta(minutes=at.minute % 5 + 5, seconds=at.second, microseconds=at.microsecond)
    recent = [b for b in before if b.close_time > start]
    if len([b for b in recent if b.close_time <= start + M5]) == 5:
        hit = candle_break(recent, bars, long)
        never = Decimal(1000)  # 1000R is never reached
        out[BE_CANDLE] = run(
            OFL.ExitPlan(BE_CANDLE, be, rr), be=lambda t: Decimal(0) if hit is not None and t >= hit else never
        )
    out[BE_25] = run(OFL.ExitPlan(BE_25, BE_POINTS[symbol] / risk, rr))

    missing = False

    def poc(t: datetime) -> tuple[Decimal, Decimal] | None:
        nonlocal missing
        fp = footprint_of(s, symbol, int((t - M5).timestamp() * 1000))
        row = poc_row(fp) if fp else None
        if row is None:
            missing = True
            return None
        return row[2], row[1]

    if cfg.ar.trail_candle_min == 5:
        x = run(OFL.ExitPlan(TRAIL_POC, be, rr), trail=poc)
        out[TRAIL_POC] = None if missing else x

    et_day = at.astimezone(ET).date()
    prior = prior_sessions(s, symbol, et_day, 4 * tick, 1, settled)
    if prior and before:
        p, opened = prior[0], _et(et_day, RTH_OPEN)
        parts = [[b for b in before if b.close_time <= opened], [b for b in before if b.close_time > opened]]
        levels = [p.low, p.high, p.val, p.poc, p.vah]
        for part in parts:
            if part:
                levels += [min(b.l for b in part), max(b.h for b in part)]
        goal = next_level(levels, entry, risk, long)
        if goal is not None:
            out[AT_LEVEL] = run(OFL.ExitPlan(AT_LEVEL, be, goal))
    done = {k: v for k, v in out.items() if v is not None}
    if settled or len(done) == 4:  # incomplete ones are tried again: footprints and bars can arrive late
        memo[key] = done
    return done


BEHIND_STACK, BEHIND_CANDLE = "Stop behind the stack", "Stop behind the candle"


def continuation(s: Any, r: Any, now: datetime, days: int = 90) -> tuple[list[dict[str, Any]], int]:
    """What the stacked-imbalance continuation would have made on the stored REAL footprints, with both stops he names.
    Setups are followed one by one (they may overlap), with the live break-even, trail, 2R and costs. Context is NOT
    checked here, and he says the entry has no edge without it. Newest candles first, PORTION new ones per call; the
    second value is how many are still to be read."""
    from sqlalchemy import select

    from app.lab import order_flow as OFL
    from app.models import Event

    cfg = r.strategy.order_flow_cfg
    fh, fm = (int(x) for x in cfg.flat_at.split(":"))
    memo = _memo(s)
    q = (
        select(Event.id, Event.symbol, Event.bar_time)
        .where(Event.event == "FOOTPRINT", Event.event_id.like("%-C-FOOTPRINT-NONE"))
        .where(Event.bar_time >= now - timedelta(days=days))
        .order_by(Event.bar_time.desc())
    )
    fresh = left = 0
    got: list[tuple[str, int, bool, Decimal]] = []  # stop, rows, first 90 minutes, net R
    for eid, symbol, when in s.execute(q).all():
        at = when.astimezone(ET)
        flat = at.replace(hour=fh, minute=fm, second=0, microsecond=0)
        if symbol not in cfg.instruments or not RTH_OPEN < at.time() < time(15, 30) or now < flat:
            continue
        key = ("stack", eid, cfg.ar.be_after_r, cfg.rr, cfg.max_risk_ticks, cfg.max_risk_ticks_mgc)
        if key not in memo:
            if fresh >= PORTION:
                left += 1
                continue
            fresh += 1
            memo[key] = _outcomes(s, r, cfg, eid, symbol, flat)
        got += [(name, n, at.time() < time(11, 0), x) for name, n, x in memo[key]]
    out = []
    for name in (BEHIND_STACK, BEHIND_CANDLE):
        rows = [g for g in got if g[0] == name]
        for label, part in (
            ("all", rows),
            ("first 90 minutes", [g for g in rows if g[2]]),
            ("4 or more imbalances", [g for g in rows if g[1] > STACK]),
        ):
            if part:
                out.append({"group": name, "value": label, **OFL.stats([g[3] for g in part])})
    return out, left


def _outcomes(s: Any, r: Any, cfg: Any, eid: int, symbol: str, flat: datetime) -> list[tuple[str, int, Decimal]]:
    from sqlalchemy import select

    from app.engine.trade_plan import fee_cover_ticks
    from app.lab import order_flow as OFL
    from app.models import Event

    payload = s.execute(select(Event.payload).where(Event.id == eid)).scalar_one()
    inst = r.instrument(symbol)
    if not payload.get("price") or not payload["footprint"]["closed"]:
        return []
    st = find_stack(payload["footprint"], payload["price"], 4 * inst.tick)
    if st is None:
        return []
    closed = st.candle.close_time
    second = _bars(s, symbol, closed, closed + M5)
    rest: list[Candle] | None = None  # the rest of the day is read only when there was an entry
    sign = 1 if st.long else -1
    far = (st.lo, st.candle.l) if st.long else (st.hi, st.candle.h)
    most = cfg.max_risk_ticks_mgc if symbol == "MGC" else cfg.max_risk_ticks
    slip = inst.slippage_ticks or r.trade_plan.slippage_ticks
    out = []
    for name, edge in zip((BEHIND_STACK, BEHIND_CANDLE), far, strict=True):
        stop = edge - sign * cfg.buffer_ticks * inst.tick
        hit = pullback(st, second, stop)
        if hit is None:
            continue
        at, entry = hit
        risk = abs(entry - stop) / inst.tick
        if not cfg.min_risk_ticks <= risk <= most:
            continue
        rest = rest if rest is not None else _bars(s, symbol, closed, flat)
        gross = OFL.follow(
            [OFL.MinuteBar(b.close_time, b.h, b.l, b.c) for b in rest if b.close_time > at],
            Direction.LONG if st.long else Direction.SHORT, entry, stop,
            OFL.ExitPlan(name, cfg.ar.be_after_r, cfg.rr), tick=inst.tick,
            fee_cover=fee_cover_ticks(inst.fee_rt, inst.tick_value), flat_at=flat, candle_min=cfg.ar.trail_candle_min,
        )  # fmt: skip
        if gross is not None:
            out.append((name, st.rows, gross - (inst.fee_rt + 2 * slip * inst.tick_value) / (risk * inst.tick_value)))
    return out
