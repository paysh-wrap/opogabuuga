"""D256 Creamer's exits, value migration, trapped-side POC and stacked-imbalance continuation: measured only."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path

import pytest

import app as app_pkg
from app.engine.trade_plan import Direction
from app.lab import creamer as C
from app.lab import order_flow as L
from app.models import Bar, Event, Signal
from tests.integration.test_order_flow import AT, _p, _rules, _run

T0 = datetime(2026, 10, 12, 14, 0, tzinfo=UTC)  # Monday 10:00 ET


def cs(start, *ohlc, v=1):
    return [C.Candle(start + timedelta(minutes=i + 1), *map(D, map(str, x)), D(v)) for i, x in enumerate(ohlc)]


def fp(buy, sell, open_at=T0, lo="100", row="1", closed=True, price=None):
    return {"open_ms": int(open_at.timestamp() * 1000), "closed": closed, "row": row, "lo": lo, "buy": buy, "sell": sell,
            "price": price}  # fmt: skip


def px(o, h, l, c):  # noqa: E741
    return {k: str(x) for k, x in zip("ohlc", (o, h, l, c), strict=True)}


def test_nothing_that_trades_imports_the_module():
    root = Path(app_pkg.__file__).parent
    users = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*.py")
        if "lab.creamer" in (t := p.read_text("utf-8")) or "import creamer" in t
    }
    assert users == {"lab/order_flow.py", "api/lab.py", "main.py"}  # main: the nightly job after the close


def test_session_profile_and_migration():
    s = C.session_profile(cs(T0, (10, 10, 10, 10), (11, 11, 11, 11), (11, 11, 11, 11), (12, 12, 12, 12), v=5), D(1))
    assert (s.low, s.high, s.poc) == (10, 12, D("11.5")) and s.val <= 11 < s.vah
    assert C.session_profile([], D(1)) is None and C.session_profile(cs(T0, (1, 1, 1, 1), v=0), D(1)) is None
    lo, hi, wide = (
        C.Session(1, 9, D(2), D(3), D(4)),
        C.Session(1, 9, D(5), D(6), D(7)),
        C.Session(1, 9, D(1), D(3), D(9)),
    )
    assert C.migration(lo, hi, True) == "with the trade" == C.migration(hi, lo, False)
    assert C.migration(lo, hi, False) == "against the trade" == C.migration(hi, lo, True)
    assert C.migration(lo, wide, True) == "sideways"


def test_trapped_poc_needs_the_wick_and_the_right_side():
    sellers, buyers = ([1, 1, 1, 1], [90, 1, 1, 1]), ([90, 1, 1, 1], [1, 1, 1, 1])
    body_high = px(102, 104, 100, 103)
    assert C.trapped_poc(fp(*sellers, price=body_high), True) == "in the wick, trapped side"
    assert C.trapped_poc(fp(*buyers, price=body_high), True) == "in the wick, other side"
    assert C.trapped_poc(fp(*sellers, price=px(100, 104, 100, 103)), True) == "not in the wick"
    top = ([1, 1, 1, 90], [1, 1, 1, 1])
    assert C.trapped_poc(fp(*top, price=px(102, 104, 100, 101)), False) == "in the wick, trapped side"
    assert C.trapped_poc(fp(*sellers), True) is None and C.trapped_poc(fp([0], [0], price=body_high), True) is None


def test_break_even_waits_for_the_last_closed_candle():
    before = cs(T0, *[(5, 10, 4, 6)] * 5, (6, 7, 5, 6))  # closed candle high 10 / low 4, then one running minute
    after = cs(T0 + timedelta(minutes=6), (6, 10, 6, 9), (9, 11, 8, 10))
    assert C.candle_break(before, after, True) == T0 + timedelta(minutes=8)  # equal to the high is not through it
    assert C.candle_break(before, after, False) is None
    down = cs(T0 + timedelta(minutes=6), (6, 7, 5, 6), (6, 7, 5, 6), (6, 7, 5, 6), (6, 7, 5, 6), (6, 6, 4, 5))
    assert C.candle_break(before, down, False) == T0 + timedelta(minutes=11)  # below 5, the low of the newer candle


def test_next_level_is_the_nearest_one_worth_taking():
    levels = [D(105), D(125), D(118), D(80)]
    assert C.next_level(levels, D(100), D(10), True) == D("1.8")
    assert C.next_level(levels, D(100), D(10), False) == 2
    assert C.next_level([D(105)], D(100), D(10), True) is None


def test_follow_hooks_leave_the_live_exit_alone():
    bars = [
        L.MinuteBar(b.close_time, b.h, b.l, b.c)
        for b in cs(T0, (100, 109, 99, 108), (108, 108, 91, 92), (92, 121, 92, 120))
    ]
    kw = {"tick": D("0.25"), "fee_cover": 2, "flat_at": T0 + timedelta(hours=6)}
    p = L.ExitPlan("x", D("0.5"), D(2))
    live = L.follow(bars, Direction.LONG, D(100), D(90), p, **kw)
    assert live == D("0.05")
    assert L.follow(bars, Direction.LONG, D(100), D(90), p, be=lambda _t: D(1000), **kw) == 2
    assert L.follow(bars, Direction.LONG, D(100), D(90), p, be=lambda _t: D("0.5"), trail=lambda _t: None, **kw) == live


UP = ([0, 40, 40, 40, 5, 5, 5, 5], [5, 5, 5, 5, 5, 5, 5, 5])


def test_find_stack_is_diagonal_and_needs_a_strong_close():
    good = px(100, 108, 100, 107)
    st = C.find_stack(fp(*UP), good, D(1))
    assert (st.long, st.rows, st.lo, st.hi) == (True, 3, 101, 104) and st.candle.close_time == T0 + timedelta(minutes=5)
    assert C.find_stack(fp(*UP), px(100, 108, 100, 104), D(1)) is None  # weak close
    assert C.find_stack(fp(*UP), good, D(2)) is None  # joined rows
    assert C.find_stack(fp([0, 40, 40, 5], [5, 5, 5, 5]), good, D(1)) is None  # only two in a row
    assert C.find_stack(fp(*UP), px(100, 100, 100, 100), D(1)) is None
    dn = C.find_stack(fp([5] * 8, [5, 5, 5, 5, 40, 40, 40, 0]), px(108, 108, 100, 101), D(1))
    assert (dn.long, dn.rows, dn.lo, dn.hi) == (False, 3, 104, 107)


def test_pullback_enters_at_the_flip_only():
    st, t = C.find_stack(fp(*UP), px(100, 108, 100, 107), D(1)), T0 + timedelta(minutes=5)
    go = cs(t, (107, 107, 105, 105), (105, 105, 103, 103), (103, 105, 103, 105))
    assert C.pullback(st, go, D(100)) == (t + timedelta(minutes=3), 105)
    assert C.pullback(st, cs(t, (107, 107, 100, 106)), D(100)) is None  # stop first
    assert C.pullback(st, cs(t, *[(107, 109, 106, 108)] * 6), D(100)) is None  # never came back: no chase
    late = cs(t, *[(104, 104, 103, 103)] * 5, (103, 106, 103, 106))
    assert C.pullback(st, late, D(100)) is None


def bar(at, o, h, l, c, v=10):  # noqa: E741
    return Bar(symbol="MNQ", tf="1", close_time=at, o=D(o), h=D(h), l=D(l), c=D(c), v=D(v), source="tv")


def ev(at, buy, sell, lo, price, closed=True):
    ms = int((at + timedelta(minutes=5)).timestamp() * 1000)
    return Event(event_id=f"MNQ1!-STD-{ms}-{'C' if closed else 'D'}-FOOTPRINT-NONE", symbol="MNQ", profile="STD", event="FOOTPRINT",
                 bar_time=at + timedelta(minutes=5),
                 payload={"price": price, "footprint": {k: v for k, v in fp(buy, sell, at, lo, closed=closed).items() if k != "price"}})  # fmt: skip


def rows_of(d, key):
    return {(x["group"], x["value"]): x for x in d[key]}


def test_lab_compares_his_exits_on_the_same_signals(authed, clock, loaded_rules):
    clock.set(AT + timedelta(hours=1))
    with authed.app.state.sessionmaker() as s:
        assert _run(s, _rules(loaded_rules), _p()).updates[0].status == "PASS"
        for back, base in ((3, 19_900), (4, 19_800)):  # Friday above Thursday: value moved up
            day = datetime(2026, 10, 12 - back, 13, 30, tzinfo=UTC)
            s.add_all(bar(day + timedelta(minutes=i + 1), base, base + 40, base, base + 20) for i in range(390))
        s.add_all(bar(AT - timedelta(minutes=9 - i), 20_005, 20_012, 20_002, 20_010) for i in range(10))
        s.add(bar(AT + timedelta(minutes=1), 20_010, 20_013, 20_009, 20_012))
        s.add(bar(AT + timedelta(minutes=2), 20_012, 20_013, 20_009, 20_010))
        s.add(bar(AT + timedelta(minutes=3), 20_010, 90_000, 20_010, 30_000))
        s.commit()
    before = authed.get("/api/lab/order-flow").json()
    got = rows_of(before, "his_exits")
    # no level above the entry: left out. The trade ended before a 5m candle closed, so the trail needed no footprint
    assert {k[0] for k in got} == {C.BE_CANDLE, C.BE_25, C.TRAIL_POC}
    assert all(
        got[(n, "as traded, same signals")]["trades"] == 1 == got[(n, "his exit")]["trades"]
        for n in (C.BE_CANDLE, C.BE_25)
    )
    assert float(got[(C.BE_25, "his exit")]["avg_r"]) > 1.5
    assert {x["group"]: x["value"] for x in before["breakdown"]}["Value migration"] == "with the trade"
    assert before["continuation"] == []


def test_point_of_control_trail_and_level_target(authed, clock, loaded_rules):
    clock.set(AT + timedelta(hours=7))
    maker = authed.app.state.sessionmaker
    cfg = _rules(loaded_rules).strategy.order_flow_cfg
    flat = AT + timedelta(hours=6)
    with maker() as s:
        friday = datetime(2026, 10, 9, 13, 30, tzinfo=UTC)
        s.add_all(bar(friday + timedelta(minutes=i + 1), 100, 118, 100, 110) for i in range(390))
        s.add_all(bar(AT - timedelta(minutes=9 - i), 99, 101, 98, 100) for i in range(10))
        path = [(100, 106, 100, 105), (105, 107, 104, 106), (106, 108, 105, 107), (107, 109, 106, 108), (108, 112, 107, 111),
                (111, 112, 107, 108), (108, 109, 96, 97), (97, 130, 97, 129)]  # fmt: skip
        s.add_all(bar(AT + timedelta(minutes=i + 1), *x) for i, x in enumerate(path))
        s.add(ev(AT, [1, 1, 50, 1], [1, 1, 50, 1], "106", px(100, 112, 100, 111)))
        s.commit()
        args = (cfg, 1, "MNQ", AT, flat, Direction.LONG, D(100), D(90), D("0.25"), 2)
        out = C.his_exits(s, *args, False)
        assert out[C.TRAIL_POC] == D("0.775")  # row 108-109 holds the most volume: stop at 107.75
        # minute 1 takes out the last closed candle (101): stop to 100.50, and minute 7 falls through it
        assert out[C.BE_CANDLE] == D("0.05")
        assert out[C.BE_25] == 2  # 25 points are 2.5R here: the stop never moved and the 2R target was reached
        assert out[C.AT_LEVEL] == D("0.05") and len(out) == 4  # Friday's high (1.8R) came after the live break-even
        assert C.his_exits(s, *args, False) is out  # finished: never calculated twice
        later = AT + timedelta(minutes=7)
        hit = C.his_exits(s, cfg, 2, "MNQ", later, flat, Direction.LONG, D(100), D(90), D("0.25"), 2, False)
        assert hit[C.AT_LEVEL] == D("1.2")  # today's high so far, 112, is nearer than Friday's


def test_a_missing_footprint_leaves_the_trail_out(authed, clock, loaded_rules):
    cfg = _rules(loaded_rules).strategy.order_flow_cfg
    with authed.app.state.sessionmaker() as s:
        s.add_all(bar(AT + timedelta(minutes=i + 1), 100, 104, 99, 103) for i in range(6))
        s.add(bar(AT + timedelta(minutes=7), 103, 130, 103, 129))
        s.commit()
        args = (cfg, 1, "MNQ", AT, AT + timedelta(hours=6), Direction.LONG, D(100), D(90), D("0.25"), 2)
        assert set(C.his_exits(s, *args, False)) == {C.BE_25}  # no candle before the entry, no footprint, no level
        assert C.his_exits(s, *args, False) is not C.his_exits(s, *args, False)  # incomplete: tried again
        assert C.his_exits(s, *args, True) is C.his_exits(s, *args, True)
        assert C.prior_sessions(s, "MNQ", date(2026, 10, 12), D(1), 2, True) == []


def test_continuation_is_measured_with_both_stops_and_never_a_signal(authed, clock):
    clock.set(T0 + timedelta(hours=7))
    t = T0 + timedelta(minutes=5)
    price = px(20_000, 20_008, 20_000, 20_007)
    with authed.app.state.sessionmaker() as s:
        s.add(ev(T0, *UP, "20000", price))
        s.add(ev(T0, *UP, "20000", price, closed=False))  # an unfinished candle can still change: never used
        s.add_all([bar(t + timedelta(minutes=1), 20_007, 20_007, 20_003, 20_004), bar(t + timedelta(minutes=2), 20_004, 20_006, 20_003, 20_005),
                   bar(t + timedelta(minutes=3), 20_005, 20_030, 20_005, 20_030)])  # fmt: skip
        s.commit()
        signals = s.query(Signal).count()
    d = authed.get("/api/lab/order-flow").json()
    got = rows_of(d, "continuation")
    assert set(got) == {(n, v) for n in (C.BEHIND_STACK, C.BEHIND_CANDLE) for v in ("all", "first 90 minutes")}
    assert all(x["trades"] == 1 and x["wins"] == 1 for x in got.values()) and d["findings"] == []
    assert d["continuation_left"] == 0
    assert authed.get("/api/lab/order-flow").json()["continuation"] == d["continuation"]
    with authed.app.state.sessionmaker() as s:
        assert s.query(Signal).count() == signals


def test_the_lab_reads_old_footprints_in_portions(authed, clock, monkeypatch):
    clock.set(T0 + timedelta(hours=7))
    monkeypatch.setattr(C, "PORTION", 1)
    flat_candle = px(20_000, 20_008, 20_000, 20_004)
    with authed.app.state.sessionmaker() as s:
        s.add_all(ev(T0 + timedelta(minutes=5 * i), *UP, "20000", flat_candle) for i in range(3))
        s.commit()
    assert [authed.get("/api/lab/order-flow").json()["continuation_left"] for _ in range(3)] == [2, 1, 0]


def snap(captured="2026-10-11T22:43:38.1311788Z", symbol="QQQ", **exposure):
    x = {"gamma_flip": 500, "call_wall": 505, "put_wall": 490, **exposure}
    return {"symbol": symbol, "price": {"last": 500, "last_update": "2026-10-09T21:00:00.351Z"}, "exposure": x,
            "snapshot_as_of": {"captured_at": captured}}  # fmt: skip


def test_gamma_levels_must_be_complete_and_known_before_the_day():
    day = date(2026, 10, 12)
    got = C.parse_gamma(snap(), day)
    assert got == {"price": "500", "flip": "500", "call": "505", "put": "490", "price_at": "2026-10-09T21:00:00+00:00"}
    bad = (snap("2026-10-12T14:00:00Z"), snap("2026-10-01T14:00:00Z"), snap(symbol="SPY"), snap(gamma_flip=None))
    for d in bad:
        with pytest.raises(ValueError):
            C.parse_gamma(d, day)
    # QQQ 500 = 20,000 on the future, so 1 QQQ point is 40 points
    assert list(C.gamma_tags(got, D(20_000), D(20_190)).values()) == ["above the flip", "at the call wall"]
    assert list(C.gamma_tags(got, D(20_000), D(19_600)).values()) == ["below the flip", "at the put wall"]
    assert list(C.gamma_tags(got, D(20_000), D(20_000)).values()) == ["below the flip", "no wall near"]


async def test_nightly_gamma_is_stored_once_and_a_failure_only_tells(authed, clock, loaded_rules, monkeypatch):
    from app.automation import state as stt
    from app.main import _gamma_levels

    app, seen, calls = authed.app, [], []
    monkeypatch.setattr(
        app.state.controller, "notify", lambda level, title, detail="", kind="general": seen.append((level, detail))
    )
    clock.set(AT + timedelta(hours=7, minutes=30))

    async def fake():
        calls.append(1)
        if len(calls) == 1:
            raise OSError("offline")
        return snap()

    monkeypatch.setattr(C, "fetch_gamma", fake)
    with app.state.sessionmaker() as s:
        await _gamma_levels(app, s, clock.now())
        assert seen == [("info", "OSError")] and stt.get_setting(s, C.GAMMA_KEY) is None
        await _gamma_levels(app, s, clock.now())
        await _gamma_levels(app, s, clock.now())
        assert len(calls) == 2 and set(stt.get_setting(s, C.GAMMA_KEY)) == {"2026-10-12"} and len(seen) == 1
        assert C.gamma_tag(s, "MNQ", AT, D(20_010)) == {}  # no futures price at that time yet
        s.add(bar(datetime(2026, 10, 9, 21, 0, tzinfo=UTC), 20_000, 20_000, 20_000, 20_000))
        s.commit()
        assert C.gamma_tag(s, "MNQ", AT, D(20_010))["Gamma, day before"] == "above the flip"
        assert C.gamma_tag(s, "MGC", AT, D(2_650)) == {} == C.gamma_tag(s, "MNQ", AT + timedelta(days=1), D(20_010))
