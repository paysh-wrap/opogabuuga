"""D252: one-time Order Flow migration, defaults, removed advisor names, the user's lower daily trade limit."""

from app.config import AdvisorCfg
from app.models import AppSetting
from app.risk import settings_store as ST


def test_defaults(loaded_rules):
    st = loaded_rules.rules.strategy
    assert st.order_flow and not st.noise and not st.candace_ict and not st.ai_duo
    assert st.order_flow_cfg.paper_only is False and st.ai_duo_cfg.paper_only is False


def test_migration_runs_once_and_keeps_later_choices(authed):
    st = authed.app.state
    base, clock = st.rules.base, st.clock
    assert authed.put(
        "/api/risk/settings", json={"changes": {"strategy.noise": True, "strategy.order_flow": False}, "note": "old"}
    ).status_code == 200
    with st.sessionmaker() as s:  # app startup already marked it: unmark to play an existing install
        s.delete(s.get(AppSetting, ST.D252_MARKER))
        s.commit()
        assert ST.make_order_flow_main(s, base, clock) is True
        mine = ST.latest(s, "standard").settings
        assert mine["strategy.order_flow"] is True and mine["strategy.noise"] is False
    assert authed.put(
        "/api/risk/settings", json={"changes": {"strategy.noise": True, "strategy.order_flow": False}, "note": "mine"}
    ).status_code == 200
    with st.sessionmaker() as s:
        assert ST.make_order_flow_main(s, base, clock) is False
        assert ST.latest(s, "standard").settings["strategy.noise"] is True


def test_removed_advisor_name_is_dropped():
    assert AdvisorCfg(skip_strategies=["ORDER_FLOW_AUCTION"]).skip_strategies == []


def test_order_flow_never_raises_a_user_trade_limit(authed):
    st = authed.app.state
    ok = authed.put("/api/risk/settings", json={"changes": {"internal.max_trades_per_day": 2}, "note": "two"})
    assert ok.status_code == 200, ok.text
    with st.sessionmaker() as s:
        st.rules.refresh(s)
    assert st.rules.rules.strategy.order_flow_cfg.max_per_day == 2
