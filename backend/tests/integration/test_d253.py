"""D253: 100K sizes and A+ grade, 4-hour bias rule, real TradingView footprint (FOOTPRINT webhook → Order Flow page)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from sqlalchemy import select

from app.config import OrderFlowCfg, load_rules
from app.engine import order_flow as OF
from app.engine.trade_plan import Direction
from app.models import Account, AuditLog, Bar, Event, Signal, Trade
from tests.conftest import WEBHOOK_SECRET
from tests.integration.test_order_flow import AT, MS, _p, _pm, _rules, _run, _run_mgc

RULES = Path(__file__).resolve().parents[3] / "config" / "rules"
# account size -> standard micros / most lost, A+ micros / most lost (100K = the user's numbers)
SIZES = {25: (1, 58, 1, 75), 50: (3, 116, 3, 150), 100: (5, 175, 5, 225), 150: (7, 262, 7, 337)}
FAST = {25: (1, 116, 150), 50: (5, 233, 300), 100: (10, 350, 450), 150: (15, 525, 675)}


# ---------------------------------------------------------------- sizes
@pytest.mark.parametrize("path", sorted(RULES.glob("lucid_*.yaml")), ids=lambda p: p.stem)
def test_plan_sizes_scale_with_the_max_loss_limit(path):
    r = load_rules(path).rules
    c = r.strategy.order_flow_cfg
    n, loss, an, aloss = SIZES[int(r.account_size) // 1000]
    assert c.size_row("STANDARD") == c.size_row(None) == (n, D(loss))
    assert c.size_row("A+") == (an, D(aloss))
    mll = min(r.eval.max_loss_limit, r.funded.max_loss_limit)
    assert D(loss) == mll * 175 // 3000 and D(aloss) <= mll * D("0.075")
    assert c.max_risk_usd >= D(aloss) and c.ar.htf_filter is False  # blocking 4h-against cut measured profit


def test_the_100k_trades_real_footprint_signals_only():
    assert load_rules(RULES / "lucid_pro_100k.yaml").rules.strategy.order_flow_cfg.ar.require_real_delta is True


def test_a_plus_config_is_validated():
    raw = yaml.safe_load((RULES / "lucid_pro_100k.yaml").read_text(encoding="utf-8"))["strategy"]["order_flow_cfg"]
    assert OrderFlowCfg.model_validate(raw).a_plus.enabled
    for bad in ({"max_loss_usd": None}, {"contracts": 1}):
        with pytest.raises(ValidationError):
            OrderFlowCfg.model_validate({**raw, "a_plus": {**raw["a_plus"], **bad}})
    off = OrderFlowCfg.model_validate({**raw, "a_plus": {"enabled": False}})
    assert off.size_row("A+") == (5, D(175))


# ---------------------------------------------------------------- grade
AR = OF.ArFields(
    env="ROTATION", fib=D("0.79"), value_side="BELOW_VAL", path_zone="INSIDE", path_side="INSIDE",
    delta_source="real", confirm_time_ms=1, key_level=None, htf_1h="BULL", htf_4h="NONE",
)  # fmt: skip
R = OF.ArRules(
    required=True, allowed_envs=("EXPANSION", "ROTATION"), location_filter=True, fib_min=D("0.705"),
    fib_max=D("0.886"), value_side="OUTSIDE_VALUE", path_filter=True, path_block_zone="MAX", confirm_max_age_min=10,
    require_real_delta=False, location_any=True, htf_filter=True,
)  # fmt: skip
AP = OF.APlusRules(enabled=True)


def test_grade_needs_every_condition():
    assert OF.grade(Direction.LONG, "ABSORPTION", AR, R, AP) == ("A+", ())
    for change, miss in (
        ({"delta_source": "est"}, "REAL_DELTA"), ({"htf_1h": "NONE"}, "HTF_1H"), ({"htf_1h": None}, "HTF_1H"),
        ({"htf_4h": "BEAR"}, "HTF_4H"), ({"htf_4h": None}, "HTF_4H"), ({"fib": D("0.5")}, "LOCATIONS"),
        ({"path_zone": "AVR+", "path_side": "ABOVE"}, "PATH_ROOM"), ({"path_zone": None}, "PATH_ROOM"),
    ):  # fmt: skip
        assert OF.grade(Direction.LONG, "ABSORPTION", replace(AR, **change), R, AP) == ("STANDARD", (miss,)), change
    assert OF.grade(Direction.LONG, "STACKED_IMBALANCE", AR, R, AP) == ("STANDARD", ("FAILED_PUSH",))
    assert OF.grade(Direction.LONG, "ABSORPTION", AR, R, OF.APlusRules()) == ("STANDARD", ("A_PLUS_OFF",))
    # a far move AGAINST the trade is room, not exhaustion; mirrored for a short
    assert OF.grade(Direction.LONG, "ABSORPTION", replace(AR, path_zone="MAX", path_side="BELOW"), R, AP)[0] == "A+"
    short = replace(AR, value_side="ABOVE_VAH", htf_1h="BEAR", htf_4h="BEAR")
    assert OF.grade(Direction.SHORT, "DELTA_DIVERGENCE", short, R, AP)[0] == "A+"


def test_an_entry_at_the_close_of_the_second_candle_is_still_in_time():
    at = AR.confirm_time_ms + 600_000
    assert OF.check_ar(Direction.LONG, at, AR, R) is None
    assert OF.check_ar(Direction.LONG, at + 1, AR, R).code == "OF_NO_CONFIRM"


def _ms(hhmm):
    h, m = (int(x) for x in hhmm.split(":"))
    return int(AT.replace(hour=h + 4, minute=m).timestamp() * 1000)  # 2026-10-12 is EDT


@pytest.mark.parametrize("path", sorted(RULES.glob("lucid_*.yaml")), ids=lambda p: p.stem)
def test_order_flow_has_its_own_hours_and_the_others_keep_theirs(path):
    r = load_rules(path).rules
    of = r.strategy.order_flow_cfg
    assert of.entry_windows == [("09:30", "15:30")] and of.entry_cutoff == "15:30"
    assert ("06:45", "09:30") in r.internal.windows and ("13:30", "15:30") in r.internal.windows


@pytest.mark.parametrize(
    ("hhmm", "status", "reason"),
    [("02:59", "SKIP", "OUTSIDE_WINDOW"), ("09:30", "PASS", None), ("11:00", "PASS", None), ("12:15", "PASS", None),
     ("15:29", "PASS", None), ("15:31", "SKIP", None)],
)  # fmt: skip
def test_order_flow_enters_from_0930_to_1530_lunch_included(client, loaded_rules, hhmm, status, reason):
    base = loaded_rules.rules
    of = base.strategy.order_flow_cfg.model_copy(update={"entry_windows": [("09:30", "15:30")], "entry_cutoff": "15:30"})
    rules = _rules(loaded_rules, order_flow_cfg=of)
    lunch = {"windows": [("06:45", "09:30"), ("09:35", "11:30"), ("13:30", "15:30")]}
    mnq = rules.instruments["MNQ"].model_copy(update=lunch)
    rules = rules.model_copy(update={"instruments": {**rules.instruments, "MNQ": mnq}})
    with client.app.state.sessionmaker() as s:
        u = _run(s, rules, _p(ms=_ms(hhmm))).updates[0]
    assert u.status == status and (reason is None or u.reason == reason)


def test_news_still_blocks_inside_the_order_flow_hours(client, loaded_rules):
    with client.app.state.sessionmaker() as s:
        u = _run(s, _rules(loaded_rules), _p(ms=_ms("12:15")), cal=lambda _d: None).updates[0]
    assert (u.status, u.reason) == ("SKIP", "CALENDAR_MISSING")


@pytest.mark.parametrize("bad", [[("15:30", "09:35")], [("9:35", "15:30")], [("09:35", "16:30")]])
def test_order_flow_hours_are_validated(bad):
    with pytest.raises(ValidationError):
        OrderFlowCfg(entry_windows=bad)


def _of(p, **kw):
    p["order_flow"].update(kw)
    return p


def test_grade_is_stored_and_4h_against_is_skipped(client, loaded_rules):
    rules = _rules(loaded_rules)
    ap = rules.strategy.order_flow_cfg.a_plus.model_copy(
        update={"enabled": True, "contracts": 3, "max_loss_usd": D(225)}
    )
    cfg = rules.strategy.order_flow_cfg
    of = cfg.model_copy(update={"a_plus": ap, "ar": cfg.ar.model_copy(update={"htf_filter": True})})
    rules = rules.model_copy(update={"strategy": rules.strategy.model_copy(update={"order_flow_cfg": of})})
    with client.app.state.sessionmaker() as s:
        assert _run(s, rules, _of(_p(ms=MS - 60_000), htf_1h="BEAR", htf_4h="BEAR")).updates == []
        a = s.query(AuditLog).filter_by(action="order_flow.skip").one()
        assert a.payload["code"] == "OF_HTF_AGAINST" and a.payload["htf_4h"] == "BEAR"
        out = _run(s, rules, _of(_p(), htf_1h="BULL", htf_4h="BULL")).updates[0]
        f = s.get(Signal, out.signal_id).features
        assert (f["of_grade"], f["of_grade_missing"]) == ("A+", [])


def test_4h_against_trades_at_the_standard_size_by_default(client, loaded_rules):
    with client.app.state.sessionmaker() as s:
        out = _run(s, _rules(loaded_rules), _of(_p(), htf_1h="BULL", htf_4h="BEAR")).updates[0]
        assert out.status == "PASS" and s.get(Signal, out.signal_id).features["of_grade"] == "STANDARD"


def test_older_indicator_still_trades_at_the_standard_size(client, loaded_rules):
    with client.app.state.sessionmaker() as s:
        out = _run(s, _rules(loaded_rules), _p()).updates[0]
        f = s.get(Signal, out.signal_id).features
        assert out.status == "PASS" and f["of_grade"] == "STANDARD"


# ---------------------------------------------------------------- real footprint
OPEN = MS - 300_000


def _fp(at_ms, *, closed, buy=(3, 0, 9), sell=(1, 4, 2), c="20001", **kw):
    f = {"open_ms": OPEN, "closed": closed, "row": "1.00", "lo": "20000.00", "buy": list(buy), "sell": list(sell)}
    return {
        "v": 1, "secret": WEBHOOK_SECRET, "id": f"MNQ1!-STD-{at_ms}-{'C' if closed else 'D'}-FOOTPRINT-NONE",
        "symbol": "MNQ1!", "profile": "STD", "tf": "5", "bar_time_ms": at_ms, "event": "FOOTPRINT", "direction": "NONE",
        "price": {"o": "20000", "h": "20002.75", "l": "20000", "c": c, "v": "19"}, "footprint": {**f, **kw},
    }  # fmt: skip


def _post(client, p):
    return client.post("/api/webhook/tradingview", content=json.dumps(p))


def test_footprint_is_stored_shown_real_and_never_trades(authed, clock):
    st = authed.app.state
    clock.set(AT - timedelta(minutes=2))
    states = dict(st.market.states)
    assert _post(authed, _fp(MS - 180_000, closed=False)).json()["ok"] is True
    clock.set(AT - timedelta(minutes=1))
    assert _post(authed, _fp(MS - 60_000, closed=False, buy=(4, 0, 9))).json()["ok"] is True
    d = authed.get("/api/orderflow?symbol=MNQ").json()
    assert d["source"] == "tick" and d["estimated"] is False and d["note"].startswith("REAL footprint")
    assert d["real"]["closed"] is False and d["real"]["live"] is True and d["tf_min"] == 5
    clock.set(AT)
    assert _post(authed, _fp(MS, closed=True, buy=(5, 0, 9))).json()["ok"] is True
    with st.sessionmaker() as s:
        evs = list(s.execute(select(Event).where(Event.event == "FOOTPRINT")).scalars())
        assert len(evs) == 1 and evs[0].processed_at is not None  # the forming copies of this bar are dropped
        assert WEBHOOK_SECRET not in json.dumps(evs[0].payload)
        assert s.query(Signal).count() == 0
    assert dict(st.market.states) == states  # the trading state never sees it
    d = authed.get("/api/orderflow?symbol=MNQ").json()
    (b,) = d["bars"]
    assert b["time_ms"] == OPEN and b["source"] == "tick" and D(b["delta"]) == 7
    assert [(D(x["p"]), D(x["bid"]), D(x["ask"])) for x in b["levels"]] == [
        (D(20000), 1, 5), (D(20001), 4, 0), (D(20002), 2, 9),
    ]  # fmt: skip
    assert d["real"] == {"bars": 1, "total": 1, "last_ms": MS, "closed": True, "live": True}
    clock.set(AT + timedelta(minutes=10))
    assert authed.get("/api/orderflow?symbol=MNQ").json()["real"]["live"] is False


def test_missing_bars_are_filled_and_labelled_estimated(authed, clock):
    clock.set(AT)
    assert _post(authed, _fp(MS, closed=True, row="2.00")).json()["ok"] is True
    with authed.app.state.sessionmaker() as s:
        for i in range(1, 11):  # 09:50-10:00 ET: ten 1-minute bars, the last five belong to the real bar
            s.add(Bar(symbol="MNQ", tf="1", close_time=AT - timedelta(minutes=10 - i), o=D(20000), h=D(20004 + i),
                      l=D(19999), c=D(20001), v=D(10), source="tv"))  # fmt: skip
        s.commit()
    d = authed.get("/api/orderflow?symbol=MNQ").json()
    assert [b["source"] for b in d["bars"]] == ["estimated", "tick"]
    assert D(d["bars"][0]["v"]) == 50 and D(d["bars"][0]["h"]) == 20009
    assert d["source"] == "mixed" and d["estimated"] is True and "1 of 2 bars" in d["note"]
    assert D(d["row_size"]) == 2  # joined rows are never split again
    assert authed.get("/api/orderflow?symbol=MGC").json()["real"] is None


@pytest.mark.parametrize(
    "bad",
    [
        {"buy": [1]}, {"buy": [1, 2, -1]}, {"buy": [], "sell": []}, {"row": "0"}, {"buy": [1] * 201, "sell": [1] * 201},
    ],
)  # fmt: skip
def test_bad_footprint_is_rejected(authed, clock, bad):
    clock.set(AT)
    assert _post(authed, _fp(MS, closed=True, **bad)).status_code == 422


def test_footprint_needs_its_fields(authed, clock):
    clock.set(AT)
    p = _fp(MS, closed=True)
    del p["footprint"]
    assert _post(authed, p).json()["code"] == "BAD_PAYLOAD"


def test_strategy_card_and_page_show_the_sizes(authed):
    c = authed.app.state.rules.rules.strategy.order_flow_cfg
    want = {
        "contracts": c.contracts,
        "max_loss_usd": str(c.max_loss_usd),
        "a_plus": {"contracts": c.a_plus.contracts, "max_loss_usd": str(c.a_plus.max_loss_usd)},
        "london": {"symbols": ["MNQ"], "window": ["03:00", "09:30"]},  # D257: no gold in London
        "medium": None,  # D266: only the 100K plans have it
        "fast": {"on": False, "contracts": c.fast.contracts, "max_loss_usd": str(c.fast.max_loss_usd),
                 "a_plus_max_loss_usd": str(c.fast.a_plus_max_loss_usd)},
        "loss_step_usd": str(c.loss_step_usd),
        "stop_cushion_usd": str(c.stop_cushion_usd),
    }
    assert authed.get("/api/orderflow?symbol=MNQ").json()["ar"]["sizes"] == want



@pytest.mark.parametrize("stem", ["lucid_pro_25k", "lucid_pro_50k", "lucid_pro_100k", "lucid_pro_150k"])
@pytest.mark.parametrize("symbol", ["MNQ", "MGC"])
def test_controller_never_trades_more_than_the_size_row(authed, clock, stem, symbol):
    """The real order path: grade A+ gets its own row, every other grade the standard one, a wide stop fewer micros."""
    from tests.integration import test_rule_matrix as M

    ctx = M.Ctx(authed.app, clock, authed, stem)
    r = ctx.set_rules({"order_flow": True})
    c, i = r.strategy.order_flow_cfg, r.instrument(symbol)
    spec = next(s for s in M.SPECS if s.mode == "ORDER_FLOW" and s.symbol == symbol)
    tight = (i.min_stop_ticks or r.trade_plan.min_stop_ticks) * i.tick * 2
    one = M.per_contract(r, symbol, tight)
    got = {}
    for grade in (None, "STANDARD", "A+", "a+"):
        aid, sid = ctx.account("EVAL"), None
        sid = ctx.signal(spec, tight, f"g{grade}")
        with ctx.st.sessionmaker() as s:
            sig = s.get(Signal, sid)
            sig.features = {**sig.features, "of_grade": grade}
            s.commit()
        res = ctx.execute(sid, aid)
        got[grade] = sum(t.qty for t in ctx.trades(aid))
        n, cap = c.size_row(grade)
        assert got[grade] == min(n, int(cap // one)), (grade, res[0].reason)
        assert got[grade] * one <= cap
        ctx.flat_all()
    assert got[None] == got["STANDARD"] == got["a+"] <= c.contracts and got["A+"] <= c.a_plus.contracts
    if stem == "lucid_pro_100k":  # a stop of about $100 per micro: the $175 cap leaves 1, never 2
        aid = ctx.account("EVAL")
        ctx.execute(ctx.signal(spec, D(100) / i.tick_value * i.tick, "w"), aid)
        assert sum(t.qty for t in ctx.trades(aid)) == 1
        ctx.flat_all()


# ---------------------------------------------------------------- London session, Fast size, loss steps
LON = {"enabled": True, "symbols": ["MGC", "MNQ"], "window": ("03:00", "09:30"), "gold": True, "max_trades": None}
STEPS = {25: (366, 500), 50: (733, 500), 100: (1100, 500), 150: (1650, 750)}  # loss step, cushion to stop at


@pytest.mark.parametrize("path", sorted(RULES.glob("lucid_*.yaml")), ids=lambda p: p.stem)
def test_london_and_loss_steps_per_plan(path):
    r = load_rules(path).rules
    of = r.strategy.order_flow_cfg
    assert of.london.model_dump() == {**LON, "gold": False, "max_trades": 1}  # D257, D267: every plan ships without gold in London
    assert of.london_on and of.london_symbols == ["MNQ"] and not of.his_hours
    assert of.windows_for("MNQ") == [("03:00", "09:30"), ("09:30", "15:30")]
    assert of.windows_for("MGC") == [("09:30", "15:30")]  # gold keeps New York
    his = of.model_copy(update={"his_hours": True})
    assert not his.london_on and all(his.windows_for(m) == [("09:30", "11:00")] for m in of.instruments)
    n, loss, a_plus = FAST[int(r.account_size) // 1000]
    assert not of.fast_on and (of.fast.contracts, of.fast.max_loss_usd, of.fast.a_plus_max_loss_usd) == (n, loss, a_plus)
    on = of.model_copy(update={"fast_on": True})
    assert on.size_row("A+", "EVAL") == (n, a_plus) and on.size_row("STANDARD", "EVAL") == (n, loss)
    for stage in ("FUNDED", "LIVE", None):  # Fast never counts outside an evaluation
        assert on.size_row("A+", stage) == of.size_row("A+", "EVAL") and on.size_row(None, stage) == of.size_row(None)
    assert (of.loss_step_usd, of.stop_cushion_usd) == STEPS[int(r.account_size) // 1000]
    assert of.stop_cushion_usd > r.internal.kill_switch_mll_distance


def _london(loaded_rules, **kw):
    base = loaded_rules.rules.strategy.order_flow_cfg
    raw = {**base.model_dump(), "instruments": ["MNQ", "MGC"], "entry_windows": [("09:30", "15:30")],
           "entry_cutoff": "15:30", "london": {**LON, **kw}}  # fmt: skip
    return _rules(loaded_rules, order_flow_cfg=OrderFlowCfg.model_validate(raw))


@pytest.mark.parametrize(
    ("symbol", "hhmm", "status", "session"),
    [("MGC", "02:59", "SKIP", "DAY"), ("MGC", "03:00", "PASS", "LONDON"), ("MGC", "09:29", "PASS", "LONDON"),
     ("MGC", "09:30", "PASS", "DAY"), ("MNQ", "02:59", "SKIP", "DAY"), ("MNQ", "03:00", "PASS", "LONDON"),
     ("MNQ", "09:29", "PASS", "LONDON")],
)  # fmt: skip
def test_both_markets_trade_london(client, loaded_rules, symbol, hhmm, status, session):
    gold = symbol == "MGC"
    with client.app.state.sessionmaker() as s:
        u = (_run_mgc if gold else _run)(s, _london(loaded_rules), (_pm if gold else _p)(ms=_ms(hhmm))).updates[0]
        assert u.status == status and s.get(Signal, u.signal_id).features["of_session"] == session


@pytest.mark.parametrize(
    ("change", "symbol", "hhmm", "status"),
    [("gold", "MGC", "03:00", "SKIP"), ("gold", "MGC", "09:29", "SKIP"), ("gold", "MGC", "09:30", "PASS"),
     ("gold", "MGC", "15:29", "PASS"), ("gold", "MNQ", "03:00", "PASS"), ("gold", "MNQ", "09:29", "PASS"),
     ("his", "MNQ", "09:29", "SKIP"), ("his", "MNQ", "09:30", "PASS"), ("his", "MNQ", "10:59", "PASS"),
     ("his", "MNQ", "11:00", "SKIP"), ("his", "MGC", "04:00", "SKIP"), ("his", "MGC", "10:00", "PASS"),
     ("his", "MGC", "11:00", "SKIP")],
)  # fmt: skip
def test_d257_switches_only_take_hours_away(client, loaded_rules, change, symbol, hhmm, status):
    rules = _london(loaded_rules, gold=change != "gold")
    if change == "his":
        cfg = rules.strategy.order_flow_cfg.model_copy(update={"his_hours": True})
        rules = rules.model_copy(update={"strategy": rules.strategy.model_copy(update={"order_flow_cfg": cfg})})
    gold = symbol == "MGC"
    with client.app.state.sessionmaker() as s:
        u = (_run_mgc if gold else _run)(s, rules, (_pm if gold else _p)(ms=_ms(hhmm))).updates[0]
    assert u.status == status and (status == "PASS" or u.reason == "OUTSIDE_WINDOW")


@pytest.mark.parametrize("bad", [("11:00", "09:30"), ("9:30", "11:00"), ("09:30", "16:30")])
def test_his_window_is_validated(bad):
    with pytest.raises(ValidationError):
        OrderFlowCfg(his_window=bad)


def test_london_off_keeps_the_day_hours(client, loaded_rules):
    one = _london(loaded_rules, symbols=["MGC"]).strategy.order_flow_cfg  # one market only stays possible
    assert one.windows_for("MNQ") == [("09:30", "15:30")] and one.session_of("MNQ", "04:00") == "DAY"
    with client.app.state.sessionmaker() as s:
        u = _run_mgc(s, _london(loaded_rules, enabled=False), _pm(ms=_ms("04:00"))).updates[0]
    assert (u.status, u.reason) == ("SKIP", "OUTSIDE_WINDOW")


@pytest.mark.parametrize("bad", [{"window": ("03:00", "09:45")}, {"window": ("09:30", "03:00")}, {"symbols": ["ES"]}, {"window": ("3:00", "09:30")}])
def test_london_is_validated(loaded_rules, bad):
    with pytest.raises(ValidationError):
        _london(loaded_rules, **bad)
    off = OrderFlowCfg(london={**LON, "symbols": ["MGC"]}, entry_windows=[("09:30", "15:30")])  # gold switched off: London is inert
    assert off.instruments == ["MNQ"] and not off.london_on and off.windows_for("MGC") == [("09:30", "15:30")]
    with pytest.raises(ValidationError):
        OrderFlowCfg(loss_step_usd=1100)


def test_controller_sizes_london_and_loss_steps(authed, clock):
    """100K through the real order path: the $ cap sizes the trade, $1,100 steps by thirds, nothing under $500, and Fast
    doubles it on an evaluation only."""
    from tests.integration import test_rule_matrix as M

    ctx = M.Ctx(authed.app, clock, authed, "lucid_pro_100k")
    r = ctx.set_rules({"order_flow": True})
    i = r.instrument("MGC")
    spec = next(s for s in M.SPECS if s.mode == "ORDER_FLOW" and s.symbol == "MGC")
    tight = (i.min_stop_ticks or r.trade_plan.min_stop_ticks) * i.tick * D("1.5")

    def per(pts):
        return M.per_contract(r, "MGC", pts)

    of = r.strategy.order_flow_cfg

    def qty(grade, lost, pts=tight, stage="EVAL"):
        aid = ctx.account(stage)
        with ctx.st.sessionmaker() as s:  # the cushion is equity - MLL: raise the MLL instead of booking losses
            s.get(Account, aid).mll += lost
            s.commit()
        qty.n += 1
        sid = ctx.signal(spec, pts, f"{qty.n}")
        with ctx.st.sessionmaker() as s:
            sig = s.get(Signal, sid)
            sig.features = {**sig.features, "of_grade": grade, "of_session": "LONDON"}
            s.commit()
        res = ctx.execute(sid, aid)
        n = sum(t.qty for t in ctx.trades(aid))
        ctx.flat_all()
        return n if n else res[0].reason

    qty.n = 0
    assert per(tight) * 5 < 175  # a tight stop reaches the micro ceiling
    assert [qty("STANDARD", x) for x in (0, 1099, 1100, 2199, 2200, 2499)] == [5, 5, 3, 3, 1, 1]
    assert qty("A+", 0) == 5 and qty("STANDARD", 2501) == "RISK_BASE_BELOW_PAUSE"
    wide = next(tight + i.tick * k for k in range(1, 400) if 3 * per(tight + i.tick * k) > 175)  # 2 micros fit
    assert [qty("STANDARD", x, wide) for x in (0, 1100, 2200)] == [2, 1, 1] and qty("A+", 0, wide) == int(225 // per(wide))
    with authed.app.state.sessionmaker() as s:
        assert s.query(AuditLog).filter(AuditLog.action == "trade.loss_step").count() == 7
    ctx.set_rules({"order_flow": True, "order_flow_cfg": of.model_copy(update={"fast_on": True})})
    assert [qty("STANDARD", x) for x in (0, 1100, 2200)] == [10, 6, 3]
    assert qty("STANDARD", 0, wide) == int(350 // per(wide)) and qty("STANDARD", 0, wide, "FUNDED") == 2
    # D266 Medium: 250 / 350, at most 8 micros, EVAL only; with Fast also saved ON the smaller size counts
    ctx.set_rules({"order_flow": True, "order_flow_cfg": of.model_copy(update={"fast_on": True, "medium_on": True})})
    assert [qty("STANDARD", x) for x in (0, 1100, 2200)] == [min(8, int(250 // per(tight))), 5, 2]
    assert qty("STANDARD", 0, wide) == int(250 // per(wide)) and qty("STANDARD", 0, wide, "FUNDED") == 2
    assert qty("A+", 0, wide) == int(350 // per(wide))


def test_london_is_a_saved_toggle_on_the_card(authed):
    def card():
        return next(x for x in authed.get("/api/strategies").json()["strategies"] if x["key"] == "order_flow")

    key = "strategy.order_flow_cfg.london.enabled"
    assert card()["london"]["symbols"] == ["MNQ"] and card()["fast"]["on"] is False  # the test plan trades MNQ only
    for on in (False, True):
        r = authed.put("/api/risk/settings", json={"changes": {key: on}, "note": "t"})
        assert r.status_code == 200, r.text
        assert authed.app.state.rules.rules.strategy.order_flow_cfg.london.enabled is on is card()["london"]["enabled"]
        r = authed.put("/api/risk/settings", json={"changes": {"strategy.order_flow_cfg.fast_on": on}, "note": "t"})
        assert r.status_code == 200 and card()["fast"]["on"] is on, r.text
        for key2, read in (
            ("strategy.order_flow_cfg.london.gold", lambda c: c.london.gold),
            ("strategy.order_flow_cfg.his_hours", lambda c: c.his_hours),
        ):
            r = authed.put("/api/risk/settings", json={"changes": {key2: on}, "note": "t"})
            assert r.status_code == 200 and read(authed.app.state.rules.rules.strategy.order_flow_cfg) is on, r.text
        assert card()["his_hours"]["on"] is on and card()["his_hours"]["window"] == ["09:30", "11:00"]


def test_d262_card_shows_the_new_york_hours_the_gate_uses(loaded_rules):
    from app.api.dashboard import _order_flow_markets

    def hours(rules, **kw):
        cfg = rules.strategy.order_flow_cfg.model_copy(update=kw)
        r = rules.model_copy(update={"strategy": rules.strategy.model_copy(update={"order_flow_cfg": cfg})})
        return _order_flow_markets({"key": "order_flow"}, r)["new_york"]

    both = ["MNQ", "MGC"]
    for on in (True, False):  # London is never part of the New York row
        assert hours(_london(loaded_rules, enabled=on)) == [{"symbols": both, "windows": [["09:30", "15:30"]]}]
    on = _london(loaded_rules)
    assert hours(on, his_hours=True) == [{"symbols": both, "windows": [["09:30", "11:00"]]}]
    assert hours(on, entry_cutoff="11:00") == [{"symbols": both, "windows": [["09:30", "11:00"]]}]
    assert hours(on, entry_cutoff="") == [{"symbols": both, "windows": [["09:30", "15:30"]]}]


def test_london_card_row_with_gold_on(loaded_rules):
    from app.api.dashboard import _order_flow_markets

    for on in (True, False):
        row = _order_flow_markets({"key": "order_flow"}, _london(loaded_rules, enabled=on))["london"]
        gold = {"setting": "strategy.order_flow_cfg.london.gold", "on": True}
        assert row == {"setting": "strategy.order_flow_cfg.london.enabled", "symbols": ["MGC", "MNQ"],
                       "enabled": on, "window": ["03:00", "09:30"], "max_trades": None, "gold": gold}  # fmt: skip
    row = _order_flow_markets({"key": "order_flow"}, _london(loaded_rules, gold=False))["london"]
    assert row["symbols"] == ["MNQ"] and row["gold"]["on"] is False  # off, but the switch stays visible


@pytest.mark.parametrize("bad", [{"contracts": 4}, {"max_loss_usd": 100}, {"a_plus_max_loss_usd": 300}])
def test_fast_is_never_below_normal(bad):
    of = load_rules(RULES / "lucid_pro_100k.yaml").rules.strategy.order_flow_cfg.model_dump()
    with pytest.raises(ValidationError):
        OrderFlowCfg.model_validate({**of, "fast": {**of["fast"], **bad}})


@pytest.mark.parametrize("path", sorted(RULES.glob("lucid_*.yaml")), ids=lambda p: p.stem)
def test_medium_size_is_off_and_only_on_100k_evaluations(path):
    r = load_rules(path).rules
    of = r.strategy.order_flow_cfg
    on = of.model_copy(update={"medium_on": True})
    assert not of.medium_on
    if int(r.account_size) != 100_000:
        assert of.medium is None and on.size_row("A+", "EVAL") == of.size_row("A+", "EVAL")
        return
    assert on.size_row("STANDARD", "EVAL") == (8, 250) and on.size_row("A+", "EVAL") == (8, 350)
    for stage in ("FUNDED", "LIVE", None):
        assert on.size_row("STANDARD", stage) == (5, 175) and on.size_row("A+", stage) == (5, 225)
    both = on.model_copy(update={"fast_on": True})
    assert both.size_row("STANDARD", "EVAL") == (8, 250) and both.medium_active and not both.fast_active


@pytest.mark.parametrize("bad", [{"contracts": 4}, {"max_loss_usd": 100}, {"a_plus_max_loss_usd": 240},
                                 {"contracts": 11}, {"max_loss_usd": 351, "a_plus_max_loss_usd": 400},
                                 {"a_plus_max_loss_usd": 451}])  # fmt: skip
def test_medium_stays_between_normal_and_fast(bad):
    of = load_rules(RULES / "lucid_pro_100k.yaml").rules.strategy.order_flow_cfg.model_dump()
    with pytest.raises(ValidationError):
        OrderFlowCfg.model_validate({**of, "medium": {**of["medium"], **bad}})


def test_medium_is_a_saved_switch(authed):
    key = "strategy.order_flow_cfg.medium_on"
    for on in (True, False):
        r = authed.put("/api/risk/settings", json={"changes": {key: on}, "note": "t"})
        assert r.status_code == 200 and authed.app.state.rules.rules.strategy.order_flow_cfg.medium_on is on, r.text


def test_medium_on_the_card():
    from app.api.dashboard import _order_flow_markets

    r = load_rules(RULES / "lucid_pro_100k.yaml").rules
    row = _order_flow_markets({"key": "order_flow"}, r)["medium"]
    assert row == {"setting": "strategy.order_flow_cfg.medium_on", "on": False, "contracts": 8, "max_loss_usd": "250",
                   "a_plus_max_loss_usd": "350"}  # fmt: skip


def test_d267_one_london_trade_then_new_york_is_free(client, loaded_rules):
    """Only a placed trade uses the London slot (open or closed); 09:30 on is not touched."""
    rules = _london(loaded_rules, max_trades=1)

    def go(s, hhmm, r=rules):
        return _run(s, r, _p(ms=_ms(hhmm))).updates[0]

    with client.app.state.sessionmaker() as s:
        first = go(s, "03:10")
        assert first.status == "PASS"
        gold = _run_mgc(s, rules, _pm(ms=_ms("03:12"))).updates[0]  # still being placed: the slot is held for MGC too
        assert (gold.status, gold.reason) == ("SKIP", "OF_LONDON_CAP")
        second = go(s, "03:30")  # the first never became a trade: the slot is free again
        assert second.status == "PASS"
        sig = s.get(Signal, second.signal_id)
        acct = Account(broker_account_id="LON1", label="LON1", stage="EVAL", drawdown_type="eod")
        s.add(acct)
        s.flush()
        s.add(Trade(account_id=acct.id, signal_id=sig.id, symbol="MNQ", direction="LONG", qty=1, entry=D("20010"),
                    risk_usd=D("20"), opened_at=AT, mode="PAPER"))  # fmt: skip
        sig.features = {**sig.features, "state": "CLOSED"}
        s.commit()
        third = go(s, "05:00")
        assert (third.status, third.reason) == ("SKIP", "OF_LONDON_CAP")
        assert go(s, "09:29").reason == "OF_LONDON_CAP"
        assert go(s, "09:30").status == "PASS"  # New York


@pytest.mark.parametrize("path", sorted(RULES.glob("lucid_*.yaml")), ids=lambda p: p.stem)
def test_d268_three_wins_stop_order_flow_only(path):
    from app.automation import state as ST
    from app.automation.controller import _strategy_day_limits

    r = load_rules(path).rules
    base = ST.day_limits(r, "EVAL")
    of = _strategy_day_limits(base, "ORDER_FLOW", r)
    assert of.stop_after_wins == 3 and of.max_consecutive_losses == base.max_consecutive_losses
    assert _strategy_day_limits(base, "NOISE", r).stop_after_wins is None


def test_d268_the_order_path_refuses_after_three_wins(authed, clock):
    from app.automation import state as ST
    from tests.integration import test_rule_matrix as M

    ctx = M.Ctx(authed.app, clock, authed, "lucid_pro_100k")
    r = ctx.set_rules({"order_flow": True})
    i = r.instrument("MGC")
    spec = next(x for x in M.SPECS if x.mode == "ORDER_FLOW" and x.symbol == "MGC")
    pts = (i.min_stop_ticks or r.trade_plan.min_stop_ticks) * i.tick * D("1.5")
    for wins, want in ((2, None), (3, "CONSECUTIVE_WINS")):
        aid = ctx.account("EVAL")
        with ctx.st.sessionmaker() as s:
            ds = ST.day_stats(s, s.get(Account, aid), clock.now())
            ds.trades, ds.win_streak = 3, wins
            s.commit()
        res = ctx.execute(ctx.signal(spec, pts, f"w{wins}"), aid)
        assert bool(ctx.trades(aid)) is (want is None) and (want is None or res[0].reason == want), res
        ctx.flat_all()
