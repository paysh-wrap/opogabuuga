"""D253 Order Flow Lab: exits followed on recorded bars, breakdown, findings, API."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from app.engine.trade_plan import Direction
from app.lab import order_flow as L
from app.models import Bar
from tests.integration.test_order_flow import AT, _p, _rules, _run

T0 = datetime(2026, 10, 12, 14, 0, tzinfo=UTC)
FLAT = T0 + timedelta(hours=6)


def bars(*hlc):
    return [L.MinuteBar(T0 + timedelta(minutes=i + 1), D(h), D(lo), D(c)) for i, (h, lo, c) in enumerate(hlc)]


def go(bs, plan=None, d=Direction.LONG, entry=100, stop=90, flat=FLAT):
    p = plan or L.ExitPlan("x", D("0.5"), D(2))
    return L.follow(bs, d, D(entry), D(stop), p, tick=D("0.25"), fee_cover=2, flat_at=flat)


def test_follow_stop_target_break_even_trail_and_flat():
    assert go(bars((101, 90, 95))) == -1
    assert go(bars((120, 90, 100))) == -1  # stop and target in one minute: the stop counts
    assert go(bars((104, 99, 103), (120, 103, 119))) == 2
    assert go(bars((105, 99, 104), (104, 100, 101))) == D("0.05")  # break-even + fee cover after +0.5R
    up = bars((106, 101, 105), (108, 104, 107), (109, 106, 108), (110, 107, 109), (111, 108, 110), (110, 100, 101))
    assert go(up) == D("0.075")  # 5m candle low 101 - 1 tick
    assert go(bars((103, 99, 102)), flat=T0 + timedelta(minutes=1)) == D("0.2")
    assert go(bars((103, 99, 102))) is None and go([]) is None and go(bars((1, 1, 1)), stop=100) is None
    assert go(bars((96, 80, 81)), d=Direction.SHORT, stop=110) == 2


def test_follow_half_off():
    half = L.ExitPlan("h", D("0.5"), D(2), D("1.5"))
    assert go(bars((115, 101, 114), (114, 100, 101)), half) == (D("1.5") + D("0.05")) / 2
    assert go(bars((115, 101, 114), (120, 112, 119)), half) == D("1.75")


def row(i, r, taken=True, skip=None, side="LONG", **exits):
    base = {n.name: D(str(r)) for n in L.exit_plans(D("0.5"), D(2))}
    return L.Row(f"2026-10-{i % 12 + 1:02d}", taken, skip, {"Side": side}, {**base, **{k: D(str(v)) for k, v in exits.items()}})


def an(rows):
    return L.analyse(rows, min_trades=20, min_sessions=10, min_gain=D("0.03"))


def test_findings_need_enough_trades_and_a_clear_result():
    few = an([row(i, -1, side="SHORT") for i in range(12)] + [row(0, 1)])
    assert few["findings"] == [] and few["taken"] == 13
    rows = [row(i, -1 if i % 4 else 1, side="SHORT") for i in range(24)] + [row(i, 1 if i % 3 else -1) for i in range(24)]
    rows += [row(i, 1 if i % 6 else -1, taken=False, skip="OF_LOCATION") for i in range(24)]
    f = an(rows)["findings"]
    assert len(f) == 2 and "Side = SHORT" in f[0] and "OF_LOCATION" in f[1]


def test_pairs_need_to_be_clearer_and_winners_are_named():
    rows = [L.Row(f"2026-10-{i % 12 + 1:02d}", True, None, {"Market": m, "Side": s}, row(i, r).r)
            for m, s, r in (("MNQ", "LONG", 1), ("MNQ", "SHORT", -1), ("MGC", "LONG", -1), ("MGC", "SHORT", 1)) for i in range(20)]  # fmt: skip
    f = an(rows)["findings"]  # no single tag stands out here, only the pairs do
    assert len(f) == 4 and f[0].startswith("Order Flow: Market = MGC with Side = LONG loses") and " wins " in f[1]
    assert L.verdict("x", D("0.5"), D("0.2"), 25, L.SURE_PAIR) == [] and L.verdict("x", D("0.5"), D("0.2"), 25, L.SURE)
    assert L.finding_key(f[0]) == L.finding_key(f[0].replace("-1.00R", "-0.40R").replace("over 20", "over 31"))


def test_nightly_pattern_check_alerts_once_and_never_breaks(authed, clock, monkeypatch):
    from app.main import _order_flow_patterns

    app, seen = authed.app, []
    monkeypatch.setattr(app.state.controller, "notify", lambda level, title, detail="", kind="general": seen.append((level, detail)))
    out = iter([["A loses (-0.50R a trade over 20 trades)."], ["A loses (-0.40R a trade over 25 trades).", "B wins"], None])
    monkeypatch.setattr(L, "report", lambda *_: {"findings": next(out)})
    with app.state.sessionmaker() as s:
        for _ in range(3):
            _order_flow_patterns(app, s, clock.now())
    assert [x[0] for x in seen] == ["info", "info", "warn"] and seen[1][1] == "B wins"
    assert authed.get("/api/lab").status_code == 200


def test_an_exit_must_win_on_old_and_new_signals():
    name = "Half off at 1.5R"
    good = [row(i, i % 2, **{name: i % 2 + 0.2 + i % 3 / 10}) for i in range(24)]
    assert [name in x for x in an(good)["findings"]] == [True]
    late = [L.Row(f"2026-11-{i + 1:02d}", True, None, {}, {**row(i, 1).r, name: D(3) if i < 18 else D("0.9")}) for i in range(24)]
    assert an(late)["findings"] == []
    assert an([])["exits"] == [] and L.mean_se([]) == (0, 0) and L.mean_se([D(2)]) == (2, 0)


def test_api_follows_stored_signals_and_leaves_open_ones_out(authed, clock, loaded_rules):
    assert authed.get("/api/lab/order-flow").json()["signals"] == 0
    clock.set(AT + timedelta(hours=1))
    with authed.app.state.sessionmaker() as s:
        u = _run(s, _rules(loaded_rules), _p()).updates[0]
        assert u.status == "PASS"
        s.commit()
    assert authed.get("/api/lab/order-flow").json()["signals"] == 0  # no bars yet: no outcome
    with authed.app.state.sessionmaker() as s:
        s.add(Bar(symbol="MNQ", tf="1", close_time=AT + timedelta(minutes=1), o=D(1), h=D(90000), l=D(1), c=D(1), v=D(1), source="tv"))
        s.commit()
    d = authed.get("/api/lab/order-flow").json()
    assert (d["signals"], d["taken"], d["findings"]) == (1, 1, [])
    assert {x["group"] for x in d["breakdown"]} >= {"Market", "Signal", "Grade", "Session", "Hour (ET)"}
    assert [x["value"] for x in d["exits"]][0] == L.NOW and all(float(x["avg_r"]) < -1 for x in d["exits"])
    assert pytest.approx(float(d["exits"][0]["total_r"])) == float(d["exits"][1]["total_r"])
