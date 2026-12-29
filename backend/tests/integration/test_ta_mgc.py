"""D84 TradingAgents MGC research inside the AI Duo button: research job (mocked subprocesses), setup → plan path,
Vibe-Trading agreement, reason codes, key-not-connected fallback, API block."""

import asyncio
import json
import os
import stat
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.bias import ta_mgc_research as TR
from app.bias.tradingagents_adapter import RunnerResult
from app.clock import FixedClock
from app.models import AuditLog, BiasDecision, Signal, TradePlanRow
from app.signals import strategy_service as SS
from tests.integration.test_ai_duo import _bars, _early, _london, _noise_signal
from tests.integration.test_bias_job import save_creds
from tests.integration.test_strategy_service import _rules, _sessions

SETUP = {"side": "LONG", "confidence": 72, "entry_low": 2700, "entry_high": 2702, "invalidation": 2690,
         "target": 2730, "valid_until": "09:00", "reasons": ["DXY falling"]}  # fmt: skip
@pytest.fixture
def db(client):
    return client.app.state.sessionmaker


def _research(s, today, setup=SETUP, error=""):
    s.add(BiasDecision(session_date=date(today.year, today.month, today.day), proxy="GLD.RS", raw_rating="x",
                       mapped="NEUTRAL", version="t",
                       reasoning=json.dumps({"setup": setup, "error": error, "report": "rep"})))  # fmt: skip
    s.commit()


def _go(s, rules, today, minutes=5):
    start = _london(today)
    return SS.run(s, rules=rules, clock=FixedClock(start), calendar=lambda _d: [], symbol="MGC", tf="1",
                  at=start + timedelta(minutes=minutes))  # fmt: skip


def _day(s, base=D(2701)):
    today = _sessions(2)[-1]
    _bars(s, "MGC", _london(today), {}, base, n=400)
    return today


def test_setup_in_zone_becomes_a_plan(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        _research(s, today)
        out = _go(s, rules, today)
        assert [u.status for u in out.updates] == ["PASS"]
        sig = s.get(Signal, out.updates[0].signal_id)
        plan = s.query(TradePlanRow).filter_by(signal_id=sig.id).one()
        assert sig.symbol == "MGC" and sig.direction == "LONG" and sig.features["mode"] == "RESEARCH"
        assert plan.mode == "AI_DUO" and plan.entry == D(2701) and plan.stop == D("2689.6")
        assert D("1.5") <= plan.rr <= D("3.0") and sig.features["paper_only"] is False
        assert sig.features["reasons"] == ["DXY falling"] and sig.features["zone"] == ["2700", "2702"]
        assert _go(s, rules, today, 6).updates == []  # one decision per day
        assert s.query(AuditLog).filter_by(action="ai_duo.decision").one().payload["code"] == "TAKEN"


def test_between_1_5r_and_2r_is_allowed_and_tagged(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        _research(s, today, {**SETUP, "target": 2721})  # 20 pts over 11.4 risk = 1.75R
        out = _go(s, rules, today)
        sig = s.get(Signal, out.updates[0].signal_id)
        assert out.updates[0].status == "PASS" and sig.features["below_preferred_2r"] is True
    with db() as s:  # and the API/ledger list shows the tag
        from app.bias.ledger import duo_decisions

        assert duo_decisions(s, ["MGC"])[0]["below_preferred_2r"] is True


@pytest.mark.parametrize(
    ("kw", "code"),
    [
        ({"setup": {**SETUP, "side": "NONE"}}, "RESEARCH_NO_TRADE"),
        ({"setup": {**SETUP, "confidence": 30}}, "SETUP_CONF_LOW"),
        ({"setup": {**SETUP, "target": 2716}}, "RR_BELOW_MIN"),
        ({"setup": {**SETUP, "invalidation": 2701.5}}, "SETUP_LEVELS_INVALID"),
        ({"setup": None}, "SETUP_MALFORMED"),
        ({"setup": {**SETUP, "valid_until": "03:02"}}, "SETUP_EXPIRED"),
        ({"setup": {**SETUP, "valid_until": "never"}}, "SETUP_MALFORMED"),
    ],
)
def test_every_refusal_is_one_logged_skip_with_a_reason_code(db, loaded_rules, kw, code):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        _research(s, today, **kw)
        out = _go(s, rules, today)
        assert [(u.status, u.reason) for u in out.updates] == [("SKIP", code)]
        assert s.query(TradePlanRow).count() == 0  # a skip carries no plan
        assert s.query(AuditLog).filter_by(action="ai_duo.decision").one().payload["code"] == code


def test_stop_too_wide_vs_the_noise_dollar_stop(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        _research(s, today, {**SETUP, "invalidation": 2670, "target": 2760})  # 31 pts risk > the 24.6 pt cap
        out = _go(s, rules, today)
        assert out.updates[0].reason == "STOP_TOO_WIDE", out.updates


def test_price_already_through_the_invalidation(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s, D(2685))  # already below the invalidation
        _research(s, today)
        assert _go(s, rules, today).updates[0].reason == "SETUP_INVALIDATED"


def test_price_above_the_zone_waits_then_skips_at_window_end(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _sessions(2)[-1]
        _bars(s, "MGC", _london(today), {}, D(2715), n=600)  # above the zone
        _research(s, today, {**SETUP, "valid_until": "11:30"})
        assert _go(s, rules, today, 5).updates == []  # keeps waiting
        assert _go(s, rules, today, 8 * 60 + 30).updates[0].reason == "NO_ENTRY_IN_ZONE"  # 11:30 ET


def test_failed_research_waits_for_the_retry_then_skips_at_window_end(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        _research(s, today, setup=None, error="timeout")
        assert _go(s, rules, today).updates == []  # the job retries every 30 min; no decision yet
        out = _go(s, rules, today, 8 * 60 + 30)  # 11:30 ET
        assert out.updates[0].reason == "RESEARCH_FAILED"


def test_without_research_no_trade_and_a_logged_skip_at_window_end(db, loaded_rules):
    rules = _early(_rules(loaded_rules, ai_duo=True))
    with db() as s:
        today = _day(s)
        assert _go(s, rules, today).updates == []
        assert _go(s, rules, today, 8 * 60 + 30).updates[0].reason == "RESEARCH_MISSING"


# ---------- research job (subprocess mocked) ----------
class FakeTA:
    def __init__(self, res):
        self.res, self.calls = res, []

    async def research(self, ticker, today, env, market, context):
        self.calls.append((ticker, market, context))
        return self.res


def _run_job(authed, ta, market="MGC", price="2700"):
    from app.crypto import Vault

    st = authed.app.state
    with st.sessionmaker() as s:
        return asyncio.run(
            TR.run_research(s, ta, Vault(st.settings.master_key.get_secret_value()), st.rules.rules, st.clock,
                            date(2026, 11, 10), st.controller.notify, market, D(price),
                            calendar=["08:30 CPI"])
        )  # fmt: skip


def test_no_key_does_nothing(authed):
    ta = FakeTA(RunnerResult(True, {"setup": SETUP}))
    assert _run_job(authed, ta) == "NOT_CONNECTED" and ta.calls == []
    d = authed.get("/api/strategies").json()["ta_mgc"]
    assert d["connected"] is False and all(m["research"] is None for m in d["markets"])


@pytest.mark.parametrize(("market", "proxy"), [("MGC", "GLD"), ("MNQ", "QQQ")])
def test_research_gets_the_futures_price_and_is_stored(authed, market, proxy):
    save_creds(authed)
    ta = FakeTA(RunnerResult(True, {"setup": SETUP, "report": "full report", "version": "0.7.1"}))
    assert _run_job(authed, ta, market, "20000") == "STORED"
    ticker, mk, ctx = ta.calls[0]
    assert (ticker, mk) == (proxy, market) and str(ctx["futures_price"]).startswith("20000")
    with authed.app.state.sessionmaker() as s:
        assert s.query(BiasDecision).one().proxy == f"{proxy}.RS"


def test_runner_failure_is_stored_and_notified_not_raised(authed):
    save_creds(authed)
    assert _run_job(authed, FakeTA(RunnerResult(False, {"error": "timeout"}))) == "ERROR"
    with authed.app.state.sessionmaker() as s:
        row = s.query(BiasDecision).one()
        assert json.loads(row.reasoning)["error"] == "timeout" and row.mapped == "NO_TRADE"
    assert any("research failed" in n["title"] for n in authed.app.state.controller.notices)


def test_api_block_shows_latest_research(authed):
    with authed.app.state.sessionmaker() as s:
        _research(s, _sessions(2)[-1])
    by = {m["symbol"]: m for m in authed.get("/api/strategies").json()["ta_mgc"]["markets"]}
    assert by["MGC"]["research"]["setup"]["side"] == "LONG" and by["MGC"]["decision"] is None
