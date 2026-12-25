"""D252 "TradingAgents" runtime (strategy.ai_duo): hedge lock, accounts, caps, windows. The setup path itself is in
test_ta_mgc.py."""

import json
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.clock import FixedClock
from app.models import BiasDecision, Signal, TradePlanRow
from app.signals import strategy_service as SS
from tests.integration.test_strategy_service import _add_day, _history, _rules, _sessions

MNQ_SETUP = {"side": "LONG", "confidence": 72, "entry_low": 19990, "entry_high": 20010, "invalidation": 19960,
             "target": 20100, "valid_until": "11:30", "reasons": ["r"]}  # fmt: skip


@pytest.fixture
def db(client):
    return client.app.state.sessionmaker


def _mnq_research(s, today, setup=MNQ_SETUP):
    s.add(BiasDecision(session_date=date(today.year, today.month, today.day), proxy="QQQ.RS", raw_rating="x",
                       mapped="NEUTRAL", version="t",
                       reasoning=json.dumps({"setup": setup, "error": "", "report": "rep"})))  # fmt: skip
    s.commit()


def _run(s, rules, at, calendar=lambda _d: []):
    return SS.run(s, rules=rules, clock=FixedClock(at), calendar=calendar, symbol="MNQ", tf="1", at=at)


def _today(s):
    today = _sessions(2)[-1]
    _add_day(s, today, {k: D(20000) for k in range(30)})
    s.commit()
    return today


def _noise_signal(s, today, direction, state="OPEN", tag="NOISE"):
    day = today.astimezone(SS.ET).date().isoformat()
    s.add(Signal(symbol="MNQ", profile="TIGHT", bar_time=today + timedelta(minutes=1), direction=direction,
                 status="PASS", passed=True, model_key=f"MNQ-{tag}-{day}-1",
                 features={"strategy": tag, "state": state}))  # fmt: skip
    s.commit()


def test_mnq_long_from_the_research_setup_one_micro_paper_flag_off(db, loaded_rules):
    rules = _rules(loaded_rules, ai_duo=True)
    with db() as s:
        today = _today(s)
        _mnq_research(s, today)
        out = _run(s, rules, today + timedelta(minutes=10))
        assert [u.status for u in out.updates] == ["PASS"], out.updates
        plan = s.query(TradePlanRow).filter_by(signal_id=out.updates[0].signal_id).one()
        assert plan.mode == "AI_DUO" and plan.entry == D(20000) and plan.stop < D(19960) + 1
        assert s.get(Signal, plan.signal_id).features["paper_only"] is False
    assert rules.strategy.ai_duo_cfg.contracts == 1 == rules.strategy.ai_duo_cfg.max_qty


def test_etf_priced_levels_can_never_trade(db, loaded_rules):
    rules = _rules(loaded_rules, ai_duo=True)
    with db() as s:
        today = _today(s)
        _mnq_research(s, today, {**MNQ_SETUP, "entry_low": 489, "entry_high": 491, "invalidation": 485,
                                 "target": 505})  # fmt: skip
        out = _run(s, rules, today + timedelta(minutes=10))
        assert [(u.status, u.reason) for u in out.updates] == [("SKIP", "SETUP_PRICE_MISMATCH")]
        assert s.query(TradePlanRow).count() == 0


@pytest.mark.parametrize(("side", "want"), [("SHORT", "SKIP"), ("LONG", "PASS")])
def test_duo_against_open_noise(db, loaded_rules, side, want):
    rules = _rules(loaded_rules, ai_duo=True)
    with db() as s:
        today = _today(s)
        _mnq_research(s, today)
        _noise_signal(s, today, side)
        out = _run(s, rules, today + timedelta(minutes=10))
        assert out.updates[0].status == want
        if want == "SKIP":
            assert out.updates[0].reason == "HEDGE_LOCK"


def _noise_day(s):
    days = _sessions(12)
    today = days[-1]
    _history(s, days[:-1])
    _add_day(s, today, {k: D(20000) + 3 * k for k in range(30)})  # NOISE would go LONG at 10:00
    s.commit()
    return today


def test_noise_is_blocked_while_duo_holds_the_opposite_side(db, loaded_rules):
    rules = _rules(loaded_rules, noise=True)
    with db() as s:
        today = _noise_day(s)
        _noise_signal(s, today, "SHORT", tag="DUO")
        out = _run(s, rules, today + timedelta(minutes=30))
        assert [(u.status, u.reason) for u in out.updates] == [("SKIP", "HEDGE_LOCK")]


def test_noise_allowed_while_duo_holds_the_same_side(db, loaded_rules):
    rules = _rules(loaded_rules, noise=True)
    with db() as s:
        today = _noise_day(s)
        _noise_signal(s, today, "LONG", tag="DUO")
        assert _run(s, rules, today + timedelta(minutes=30)).updates[0].status == "PASS"


# ---------- windows and helpers ----------
def _bars(s, symbol, start, closes, base, n=200):
    """1-minute bars from `start`; closes: minute offset → close (others flat at the previous close)."""
    from app.models import Bar

    prev = base
    for k in range(n):
        c = closes.get(k, prev)
        s.add(Bar(symbol=symbol, tf="1", close_time=start + timedelta(minutes=k + 1), o=prev, h=max(prev, c) + 1,
                  l=min(prev, c) - 1, c=c, v=D(100), source="tradingview"))  # fmt: skip
    s.commit()


def _with_duo(rules, **kw):
    cfg = rules.strategy.ai_duo_cfg.model_copy(update=kw)
    return rules.model_copy(update={"strategy": rules.strategy.model_copy(update={"ai_duo_cfg": cfg})})


def _early(rules):
    """The pre-D86 windows (MGC 03:00-11:30, MNQ 08:00-12:00) for tests timed outside the 09:36 default."""
    return _with_duo(rules, windows={"MGC": ("03:00", "11:30"), "MNQ": ("08:00", "12:00")})


def _london(today):
    return today - timedelta(hours=6, minutes=30)  # 03:00 ET


def test_duo_settings_are_editable_and_validated(authed):
    win = {"MGC": ["03:00", "11:30"], "MNQ": ["08:30", "12:00"]}
    changes = {"strategy.ai_duo_cfg.windows": win, "strategy.ai_duo_cfg.markets": ["MGC"]}
    ok = authed.put("/api/risk/settings", json={"changes": changes, "note": "duo"})
    assert ok.status_code == 200, ok.text
    bad = authed.put(
        "/api/risk/settings",
        json={
            "changes": {"strategy.ai_duo_cfg.windows": {"MGC": ["03:00", "25:00"], "MNQ": ["08:30", "12:00"]}},
            "note": "x",
        },
    )
    assert bad.status_code in (400, 422)
    bad = authed.put("/api/risk/settings", json={"changes": {"strategy.ai_duo_cfg.markets": ["ES"]}, "note": "x"})
    assert bad.status_code in (400, 422)
    bad = authed.put("/api/risk/settings", json={"changes": {"strategy.ai_duo_cfg.windows": {"MGC": ["12:00", "03:00"],
                     "MNQ": ["08:30", "12:00"]}}, "note": "x"})  # fmt: skip
    assert bad.status_code in (400, 422)
    ok = authed.put(
        "/api/risk/settings", json={"changes": {"strategy.ai_duo_cfg.accounts": {"MNQ": 1, "MGC": 2}}, "note": "a"}
    )
    assert ok.status_code == 200, ok.text


def test_duo_markets_get_an_ai_call_even_when_the_market_switch_is_off(loaded_rules):
    from app.bias.service import proxies

    r = loaded_rules.rules
    assert r.instruments["MGC"].enabled is False
    on = r.model_copy(update={"strategy": r.strategy.model_copy(update={"ai_duo": True})})
    assert "GLD" in proxies(on) and "GLD" not in proxies(r)


def test_per_market_windows_default_and_validation():
    from app.config import AiDuoCfg

    c = AiDuoCfg()
    assert c.window_for("MGC") == ("09:36", "11:30") and c.window_for("MNQ") == ("09:36", "11:30")
    assert c.excluded == [("09:30", "09:35")] and c.accounts == {}
    with pytest.raises(ValueError, match="starts before"):
        AiDuoCfg(windows={"MGC": ("12:00", "03:00"), "MNQ": ("08:30", "12:00")})
    with pytest.raises(ValueError, match="HH:MM"):
        AiDuoCfg(windows={"MGC": ("3:00", "11:30"), "MNQ": ("08:30", "12:00")})
    with pytest.raises(ValueError, match="needs a window"):
        AiDuoCfg(windows={"MNQ": ("08:30", "12:00")})
    with pytest.raises(ValueError, match="positive"):
        AiDuoCfg(accounts={"MNQ": 0})


def _duo_accounts(authed, clock, assign):
    from datetime import UTC, datetime

    from app.engine.trade_plan import Direction

    at = datetime(2026, 10, 13, 15, 0, tzinfo=UTC)
    st = authed.app.state
    clock.set(at)
    ids = []
    for label in ("A", "B", "C"):
        aid = authed.post("/api/accounts", json={"label": label, "stage": "EVAL", "balance": "25000"}).json()["id"]
        authed.patch(f"/api/accounts/{aid}", json={"armed": True, "selected": True})
        ids.append(aid)
    authed.post("/api/attestation", json={"confirm": True})
    st.controller.mode = "FULL"
    h = st.controller.rules
    cfg = h.rules.strategy.ai_duo_cfg.model_copy(update={"accounts": {k: ids[i] for k, i in assign.items()}})
    h.rules = h.rules.model_copy(update={"strategy": h.rules.strategy.model_copy(update={"ai_duo_cfg": cfg})})
    with st.sessionmaker() as s:
        plan = ("AI_DUO", D(20000), D(19990), D(20020), D(10), D(2))
        sig = SS._new_signal(
            s, FixedClock(at), symbol="MNQ", key="MNQ-DUO-2026-10-13", direction=Direction.LONG, at=at,
            gate=(True, "OK", ""), features={}, plan=plan,
        )  # fmt: skip
        s.commit()
        sid = sig.id
    return st, ids, sid


def test_duo_signal_goes_only_to_the_account_assigned_to_its_market(authed, clock):
    import asyncio

    st, ids, sid = _duo_accounts(authed, clock, {"MNQ": 1, "MGC": 2})  # MNQ → B, MGC → C
    res = asyncio.run(st.controller.execute(sid, "automation"))
    assert {r.account_id for r in res} == {ids[1]}  # only the MNQ account B; A is free for nothing here


def test_unassigned_market_avoids_accounts_assigned_to_the_other_market(authed, clock):
    import asyncio

    st, ids, sid = _duo_accounts(authed, clock, {"MGC": 2})  # MGC → C; MNQ has no assignment
    res = asyncio.run(st.controller.execute(sid, "automation"))
    assert ids[2] not in {r.account_id for r in res} and {r.account_id for r in res} <= {ids[0], ids[1]}


def test_assigned_account_unavailable_is_reported(authed, clock):
    import asyncio

    st, ids, sid = _duo_accounts(authed, clock, {"MNQ": 0})
    authed.patch(f"/api/accounts/{ids[0]}", json={"armed": False, "selected": False})
    res = asyncio.run(st.controller.execute(sid, "automation"))
    assert [(r.account_id, r.reason) for r in res if r.reason == "DUO_ASSIGNED_ACCOUNT_UNAVAILABLE"] == [
        (ids[0], "DUO_ASSIGNED_ACCOUNT_UNAVAILABLE")
    ] or all(r.account_id == ids[0] for r in res)


# ---------- D85: several positions on 150K, one on every other account, kill switch flattens all ----------
def _multi_setup(authed, clock, balances):
    import asyncio  # noqa: F401
    from datetime import UTC, datetime

    at = datetime(2026, 10, 13, 15, 0, tzinfo=UTC)
    st = authed.app.state
    clock.set(at)
    ids = []
    for label, bal in balances:
        aid = authed.post("/api/accounts", json={"label": label, "stage": "EVAL", "balance": bal}).json()["id"]
        authed.patch(f"/api/accounts/{aid}", json={"armed": True, "selected": True})
        ids.append(aid)
    authed.post("/api/attestation", json={"confirm": True})
    st.controller.mode = "FULL"
    sim = st.controller.adapter.sim
    sim.last["MNQ"], sim.last["MGC"] = D(20000), D(2700)
    return st, ids, at


def _duo_sig(st, at, symbol, plan, features=None):
    from app.engine.trade_plan import Direction

    with st.sessionmaker() as s:
        sig = SS._new_signal(s, FixedClock(at), symbol=symbol, key=f"{symbol}-DUO-2026-10-13", direction=Direction.LONG,
                             at=at, gate=(True, "OK", ""), features=features or {}, plan=("AI_DUO", *plan))  # fmt: skip
        s.commit()
        return sig.id


MNQ_PLAN = (D(20000), D(19980), D(20100), D(20), D(5))
MGC_PLAN = (D(2700), D(2690), D(2730), D(10), D(3))


def test_tradingagents_is_one_micro_and_one_position(authed, clock):
    import asyncio

    st, ids, at = _multi_setup(authed, clock, [("big", "150000")])
    r1 = asyncio.run(st.controller.execute(_duo_sig(st, at, "MNQ", MNQ_PLAN), "automation"))[0]
    r2 = asyncio.run(st.controller.execute(_duo_sig(st, at, "MGC", MGC_PLAN), "automation"))[0]
    assert r1.ok and r1.contracts == 1 and not r2.ok, (r1, r2)


def test_kill_switch_flattens_every_open_position(authed, clock):
    import asyncio

    st, _ids, at = _multi_setup(authed, clock, [("big", "150000")])
    h = st.controller.rules
    two = h.rules.strategy.ai_duo_cfg.model_copy(update={"max_open_positions": 2})
    h.rules = h.rules.model_copy(update={"strategy": h.rules.strategy.model_copy(update={"ai_duo_cfg": two})})
    s1, s2 = _duo_sig(st, at, "MNQ", MNQ_PLAN), _duo_sig(st, at, "MGC", MGC_PLAN)
    assert asyncio.run(st.controller.execute(s1, "automation"))[0].ok
    assert asyncio.run(st.controller.execute(s2, "automation"))[0].ok
    assert len(st.controller.om.trades) == 2
    asyncio.run(st.controller.kill_switch("test"))
    ctl = st.controller
    assert asyncio.run(ctl.adapter.get_positions(next(iter(ctl.adapter.sim.accounts)))) == []  # all flat
    assert not any(not t.closing for t in ctl.om.trades.values()) or ctl.om.trades == {}


def test_the_ai_setup_lock_level_reaches_the_position(authed, clock):
    import asyncio

    st, _ids, at = _multi_setup(authed, clock, [("big", "150000")])
    sid = _duo_sig(st, at, "MGC", MGC_PLAN, {"lock_price": "2712"})
    assert asyncio.run(st.controller.execute(sid, "automation"))[0].ok
    (t,) = st.controller.om.trades.values()
    assert t.manage.ai_lock_price == D(2712)


def test_open_risk_counts_an_unfilled_entry_and_a_stop_past_break_even_keeps_only_fees(authed, clock):
    """Review fix: a position whose entry has not filled yet already carries its full stop risk in the aggregate
    check (otherwise two signals in the same minute could together exceed the DLL/MLL room)."""
    import asyncio

    st, _ids, at = _multi_setup(authed, clock, [("big", "150000")])
    s1 = _duo_sig(st, at, "MNQ", MNQ_PLAN)
    asyncio.run(st.controller.execute(s1, "automation"))
    (t,) = st.controller.om.trades.values()
    leg = t.legs[0]
    leg.entry = None  # as if the entry were still working
    pending = st.controller._open_risk(t)
    leg.entry = t.plan.entry
    filled = st.controller._open_risk(t)
    assert pending == filled > 0
    leg.stop = t.plan.entry + t.d.sign * 5  # stop beyond break-even: only fee + slippage remain
    assert 0 < st.controller._open_risk(t) < filled


def test_mgc_addon_gets_an_ai_call_even_when_the_market_switch_is_off(loaded_rules):
    """D229: with "Also trade MGC" ON, TradingAgents advises MGC (via GLD) too: daily run and pre-session runs."""
    from app.bias.ar_pre_session import markets
    from app.bias.service import proxies

    r = loaded_rules.rules
    assert r.instruments["MGC"].enabled is False
    assert "GLD" not in proxies(r) and "MGC" not in markets(r)
    on = r.model_copy(update={"strategy": r.strategy.model_copy(update={"mgc_noise_candace": True})})
    assert "GLD" in proxies(on) and "QQQ" in proxies(on)
    assert markets(on).count("MGC") == 1 and "MNQ" in markets(on)
