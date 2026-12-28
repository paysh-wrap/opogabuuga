"""D95: static checks on pine/Paytience_OrderFlow.pine (no Pine compiler in CI)."""

import re
from pathlib import Path

from app.engine.order_flow import KINDS
from tests.unit.test_pine_static import _scan

SRC = (Path(__file__).resolve().parents[3] / "pine" / "Paytience_OrderFlow.pine").read_text(encoding="utf-8")


def test_header_attribution_and_contract():
    assert SRC.startswith("//@version=6\n") and "PERSONAL USE ONLY" in SRC and "UNVERIFIED" in SRC
    assert '"profile":"STD"' in SRC and 'timeframe.period != "5"' in SRC and "quiet" not in SRC.split("indicator(")[1]  # D247
    assert '"-ORDER_FLOW-" + dir' in SRC and '"secret":"\' + secret' in SRC  # id ends -DIRECTION (D12)
    assert set(re.findall(r'cKindNow := "([A-Z_]+)"', SRC)) == {"ABSORPTION", "DELTA_DIVERGENCE", "STACKED_IMBALANCE"}
    assert set(re.findall(r'cKindNow := "([A-Z_]+)"', SRC)) <= KINDS
    assert "\t" not in SRC and "request.security_lower_tf" in SRC and "barstate.isconfirmed" in SRC


def test_brackets_and_quotes_balanced():
    stmt = ""
    for ln in (x for x in SRC.splitlines() if x.strip() and not x.lstrip().startswith("//")):
        code, open_str = _scan(ln)
        assert not open_str, ln
        stmt += code
        if (
            stmt.count("(") == stmt.count(")")
            and stmt.count("[") == stmt.count("]")
            and stmt.count("{") == stmt.count("}")
        ):
            stmt = ""
    assert stmt == ""


def test_d96_markets_guard():
    assert 'syminfo.root != "MNQ" and syminfo.root != "MGC"' in SRC and "MGC1!" in SRC


def test_d101_ar_model_layers_in_alert():
    """D101: the alert carries the four AR layers with the field names the webhook schema expects."""
    from app.webhook.schemas import OrderFlowFields

    for f in ("env", "location_zone", "fib", "value_side", "path_zone", "path_side", "delta_source", "confirm_time",
              "absorption_low", "absorption_high", "stacked"):  # fmt: skip
        assert f'"{f}":' in SRC, f
        assert f in OrderFlowFields.model_fields, f
    assert "request.footprint(" in SRC and '"real" : "est"' in SRC  # real delta, estimated fallback, labelled
    for z in (
        '"COMPRESSION"',
        '"EXPANSION"',
        '"ROTATION"',
        '"L1", "AVR-", "AVR", "AVR+", "MAX"',
        "0.705",
        "0.886",
        "1.1",
    ):
        assert z in SRC, z
    assert (
        '"1800-0300", "America/New_York"' in SRC and "ta.atr(20)" in SRC and "lookahead = barmerge.lookahead_on" in SRC
    )


def test_d108_casper_fields_in_alert():
    """D108: the Casper refinement fields are sent with the names the webhook schema expects."""
    from app.webhook.schemas import OrderFlowFields

    for f in ("close_pos", "cvd_slope", "open_vs_value", "prior_va_width_atr"):
        assert f'"{f}":' in SRC, f
        assert f in OrderFlowFields.model_fields, f
    assert '"0930-1600", "America/New_York"' in SRC and "f_vaMap(rthProf)" in SRC and "math.sum(delta, cvdBars)" in SRC


def test_lvn_profile_spread_and_0886_invalidation_on_both_timings():
    """Bar volume covers every row low..high; the 1-minute path gets the same close-beyond-0.886 rule."""
    assert "for r = r0 to r1" in SRC and "volume / (r1 - r0 + 1)" in SRC
    assert "if falling and prevV <= rpv * lvnPct / 100" in SRC
    assert "if swingOk and (barstate.isconfirmed or entry1m)" in SRC and "mClose" not in SRC
    assert "deadDir == sig and not held" in SRC


def test_d253_entry_at_the_flip_and_never_after_the_failure_broke():
    """1-minute timing is the default; price through the absorption cancels the setup in both timings."""
    assert 'entry1m   = input.bool(true, ' in SRC
    assert "low <= aLo - bufTicks * syminfo.mintick" in SRC and "high >= aHi + bufTicks * syminfo.mintick" in SRC
    assert "math.min(timenow, time_close)" in SRC  # a flip in the last minute stays inside the 10-minute limit
    assert "not na(mT) and cDir != 0 and not gone" in SRC and "bool broken = gone or (" in SRC


def test_d253_footprint_message_and_higher_timeframes():
    """D253: the page's FOOTPRINT message carries exactly the schema fields and is sent from real footprints only."""
    from app.webhook.schemas import FootprintFields, OrderFlowFields

    part = SRC.split('"footprint":{')[1].split("alert(fMsg")[0]
    assert set(re.findall(r'"([a-z_]+)":', part)) == set(FootprintFields.model_fields)
    assert "if barstate.isrealtime and real and fpDue" in SRC and "-FOOTPRINT-NONE" in SRC
    assert "total / 150.0" in SRC  # at most 150 rows, so the text stays far below TradingView's limit
    for f in ("htf_1h", "htf_4h"):
        assert f'"{f}":"' in SRC and f in OrderFlowFields.model_fields
    assert SRC.count("request.footprint(") == 1 and "t[1]" in SRC  # closed higher-timeframe bars only
