"""Rule profile loader (§1.7, §23).

- Every YAML float is parsed as Decimal (exact). Money/prices never touch binary floats.
- Lines marked `# VERIFY` are reported as dotted key paths so the UI can show gold badges.
- Typed Pydantic models make the config the single, validated source of rule numbers.
"""

from __future__ import annotations

import copy
import re
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

# ---------- YAML → Decimal loader ----------


class _DecimalLoader(yaml.SafeLoader):
    pass


def _decimal_float(loader: yaml.SafeLoader, node: yaml.ScalarNode) -> Decimal:
    return Decimal(str(loader.construct_scalar(node)).replace("_", ""))


_DecimalLoader.add_constructor("tag:yaml.org,2002:float", _decimal_float)


@lru_cache(maxsize=64)
def _parse_yaml_decimal(text: str) -> dict[str, Any]:
    data = yaml.load(text, Loader=_DecimalLoader)  # noqa: S506 - SafeLoader subclass
    if not isinstance(data, dict):
        raise ValueError("rules YAML must be a mapping")
    return data


def load_yaml_decimal(text: str) -> dict[str, Any]:
    """Speed audit 2026-12-08: parsing is cached on the exact text (an edited file is new text → parsed again); each
    caller gets its own deep copy, so nothing a caller changes can leak into the cache or another caller."""
    return copy.deepcopy(_parse_yaml_decimal(text))


PRESETS_PATH = Path(__file__).resolve().parents[2] / "config" / "strategy_presets.yaml"


@lru_cache(maxsize=1)
def load_presets() -> dict[str, dict[str, Any]]:
    """D82: the NOISE strategy presets (config/strategy_presets.yaml), keyed by preset id."""
    data = load_yaml_decimal(PRESETS_PATH.read_text(encoding="utf-8"))
    presets = data.get("presets")
    if not isinstance(presets, dict) or not presets:
        raise ValueError("strategy_presets.yaml needs a non-empty `presets` mapping")
    return presets


_KEY_RE = re.compile(r"^(\s*)([A-Za-z0-9_]+)\s*:(.*)$")


def find_verify_paths(text: str) -> list[str]:
    """Dotted paths of keys whose line carries a `# VERIFY` marker (applies to all children)."""
    stack: list[tuple[int, str]] = []
    out: list[str] = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = _KEY_RE.match(raw)
        if not m:
            continue
        indent, key = len(m.group(1)), m.group(2)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        stack.append((indent, key))
        if "# VERIFY" in raw:
            out.append(".".join(k for _, k in stack))
    return out


# ---------- typed models ----------

D = Decimal
DrawdownType = Literal["eod", "intraday"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Purchase(_M):
    drawdown_type: DrawdownType
    dll_enabled: bool
    consistency_pct: D | None


class MaxContracts(_M):
    minis: int
    micros: int


class EvalRules(_M):
    profit_target: D
    consistency_max_day_pct: D | None  # None = no eval consistency rule (LucidPro: 40, plan card 2026-11-13)
    min_profitable_days: int
    max_loss_limit: D
    drawdown_type: DrawdownType
    daily_loss_limit: D | None  # None = no DLL
    dll_scale_above_lock_pct: D | None = Field(
        default=None, gt=0, le=100
    )  # LucidScale DLL (LucidPro), see risk/lucid_scale
    lock_trigger: D
    lock_level: D
    news_allowed_by_firm: bool
    news_breach_min_before: int
    news_breach_min_after: int


class PayoutRules(_M):
    split: D
    buffer: D
    min_request: D
    min_cycle_profit: D
    max_first: D | None = None  # cap on payout #1
    max_next: D | None = None  # cap on payouts #2+
    max_pct_of_profit: D | None = None  # LucidFlex: 50% of cycle profit
    min_profitable_days: int = 0  # LucidFlex: 5 days ≥ min_day_profit per cycle
    min_day_profit: D = D(0)
    max_payouts: int | None = None
    lock_mll_on_payout: bool = False  # LucidFlex: MLL moves to the locked level once a payout is requested


class ScaleTier(_M):
    profit_from: D
    micros: int


class PayoutConsistencyCfg(_M):
    """D89: Lucid's payout-eligibility consistency rule (LucidPro funded). Limit = `pct`, or `legacy_pct` for accounts
    purchased/reset on or before `legacy_cutoff`. A payout may only be requested while largest day ≤ limit × profit."""

    pct: D = Field(gt=0, le=100)
    legacy_pct: D = Field(gt=0, le=100)
    legacy_cutoff: datetime

    @model_validator(mode="after")
    def _check(self) -> PayoutConsistencyCfg:
        if self.legacy_cutoff.tzinfo is None:
            raise ValueError("legacy_cutoff needs a time zone offset, e.g. 2025-11-28T15:00:00-05:00")
        if self.legacy_pct > self.pct:
            raise ValueError("legacy_pct can't be looser than pct")
        return self


class FundedRules(_M):
    max_loss_limit: D
    drawdown_type: DrawdownType
    lock_trigger: D
    lock_level: D
    daily_loss_limit: D | None
    dll_scale_above_lock_pct: D | None = Field(default=None, gt=0, le=100)  # LucidScale DLL (LucidPro)
    consistency_max_day_pct: D | None
    news_breach_min_before: int
    news_breach_min_after: int
    max_daily_profit_live_trigger: D | None
    news_allowed_by_firm: bool = False
    scaling: list[ScaleTier] | None = None  # LucidFlex funded: max micros by cycle profit
    payouts_to_live: int | None = None
    payouts_live_review: int | None = None
    payout_consistency: PayoutConsistencyCfg | None = None  # D89 (LucidPro only; None = no such rule)
    payout: PayoutRules


class LiveRules(_M):
    starting_balance: D
    max_loss_limit: D
    drawdown_type: DrawdownType
    lock_trigger: D
    lock_level: D
    sim_payout_cap_on_move: D


class SessionRules(_M):
    flat_by: str
    reopen: str


class Behavior(_M):
    min_hold_seconds: D = Field(ge=D(7), le=D(60))  # user: ≥ 7 s (D121/B4); plans use 7.5 s
    firm_microscalp_hold_seconds: int
    rapid_trade_warn_pct: D
    firm_microscalp_pct: D
    no_hedging: bool
    hedge_lock_scope: str
    max_funded_per_household: int
    max_total_accounts: int
    max_open_positions_per_account: int
    inactivity_alert_days: int
    firm_inactivity_delete_days: int


class ContractCfg(_M):
    """Real futures contract for orders (app/contracts.py). override pins one, e.g. "MGCG7" (exchange holidays)."""

    months: str
    roll: Literal["fnd", "expiry"]
    roll_days: int = Field(ge=0, le=20)
    override: str | None = None


class Instrument(_M):
    tick: D
    tick_value: D
    fee_rt: D
    enabled: bool
    group: str
    super_group: str
    bias_proxy: str
    exchange: Literal["CME", "CBOT", "COMEX", "NYMEX"]
    tv_symbol: str
    contract: ContractCfg | None = None  # orders go to the real contract (MGCZ6), not the continuous MGC1!
    stop_buffer_ticks: int | None = None
    min_stop_ticks: int | None = None
    slippage_ticks: int | None = None
    windows: list[tuple[str, str]] | None = None  # per-market entry windows (ET); falls back to internal.windows
    intraday_windows: list[tuple[str, str]] | None = None  # D37 H1: normal Intraday mode only (not low risk/1:1/scalp)
    news_after_min: int | None = None  # no entries until N min after a high-impact release (falls back to firm rule)
    trend_filters: bool = True  # D52: False → this market ignores filters.trend (MNQ takes every setup)


class TradePlanCfg(_M):
    rr_min: D
    rr_max: D
    stop_buffer_ticks: int
    min_stop_ticks: int
    slippage_ticks: int
    one_entry_per_model: bool


class Cooldown(_M):
    streak: int
    sessions: int
    in_scalp: bool = True  # D38 (user): false = the model-fail cooldown does not pause Scalp mode


class TrendFilter(_M):
    """D44: trade only on the side of these trend indicators (all OFF by default; switch on after research)."""

    vwap: bool = False  # session VWAP (resets 18:00 ET)
    ema200_5m: bool = False  # EMA 200 on 5-minute bars
    utbot_5m: bool = False  # UT Bot (key 1, ATR 10) on 5-minute bars
    squeeze_5m_15m: bool = False  # D45: Squeeze Momentum [LazyBear] rising in the trade direction on 5m AND 15m


class Filters(_M):
    c1_min_range_atr: D
    htf_atr_period: int
    model_fail_cooldown: Cooldown
    # D35: G4 (MSO trend/osc agrees) and G5 (CHoCH/BoS after the sweep) as hard gates (true) or score-only (false).
    # Both still earn/lose score points either way.
    require_mso_agree: bool = True
    require_structure_break: bool = True
    # D35: in limit_cisd entry mode, T1 already touched is not a skip (the limit only fills on a full retrace to CISD)
    t1_through_ok_with_limit: bool = False
    # D36 blend: a setup WITHOUT a CHoCH/BoS after the sweep may trade, but its target is capped at this R
    # (closer target → higher hit rate). None = no cap. Setups with a structure break keep the normal R:R window.
    no_break_rr_cap: D | None = None
    trend: TrendFilter = TrendFilter()


class NoiseCfg(_M):
    """D55 (user-approved 2026-11-09): noise-area intraday momentum (Zarattini, Aziz & Barbon 2024) on MNQ RTH.
    Verified on Databento 2019–2026 (docs/results/2026-11-09_session9_strategy_research.md): hourly checks + 1%
    emergency stop → held-out 2024–2026 440 trades, 45.0% win, PF 1.33. Changing these values is NOT verified."""

    symbol: str = "MNQ"
    lookback_days: int = 14  # σ_t = mean |close_t / open − 1| at minute t over the previous N RTH sessions
    min_history_days: int = 10  # fewer stored sessions (warm-up from TradingView heartbeats) → no signal
    min_bars_per_day: int = 300  # an RTH session with fewer 1-minute bars is left out of σ (gaps in the feed)
    check_minutes: int = 60  # decisions on the bar closing at 10:00, 11:00, … (first_check + k·check_minutes)
    first_check: str = "10:00"
    last_check: str = "15:30"  # last time a NEW entry may be decided (hourly → 15:00 is the last check)
    flat_at: str = "16:00"  # every NOISE position is closed on the 16:00 bar
    emergency_stop_pct: D = D("0.01")  # broker-side safety stop, 1% of price (0.3–0.5% cut winners — research)
    take_profit_pct: D = D("0.10")  # broker-side far target (safety only; the trailing rule exits)
    # D58 (user 2026-11-09): fixed-dollar emergency stop per contract (replaces emergency_stop_pct when set). 5-year
    # study (docs/results/session10 §10–12): $250 ties 1% on PF (1.36 vs 1.35), no losing year, worst trade −$250.
    emergency_stop_usd: D | None = D("250")
    max_entries_per_day: int = 3
    # D115: fallback size when the plan has no size_table (Daily 25K); per plan in config/rules/*.yaml. Every
    # pre-trade risk check still applies (firm/internal max, DLL/MLL worst case, plan per-trade cap, split, hedge).
    contracts: int = Field(default=1, ge=1)
    roll_gap_pct: D = D("0.015")  # |RTH open / prior RTH close − 1| above this → contract roll or shock: no trades
    # D82 (preset C, D75-P1): once a trade is trigger pts in profit the stop moves to entry + lock pts (ratchet); a
    # locked-stop exit ends NOISE for the day. None = no lock. Both set together (management/profit_lock.py).
    profit_lock_trigger_pts: D | None = None
    profit_lock_pts: D | None = None
    # D123 (user 2026-11-11): no NEW NOISE entries on these New York weekdays (0 = Monday). Session-19 refine study:
    # skip-Monday beat the baseline in-sample AND held-out (J win 55.0→59.5 %, PF 1.53→1.72, Pro 25K pass 62→69 %);
    # evidence weak (year-concentrated) — docs/results/session19/refine/RESULTS.md R6.
    skip_weekdays: list[int] = Field(default_factory=list)
    # D132 (user 2026-11-12): optional alternative lock trigger for the Strategy-page toggle strategy.noise_lock_alt
    # (80 pt in the plans — EXPERIMENTAL, likely chance: session19/more/RESULTS.md 6a J PF 1.89, IS-neutral).
    # The lock distance (profit_lock_pts, entry +10) is the same either way.
    profit_lock_trigger_alt_pts: D | None = None
    paper_only: bool = False  # plan-file opt-in (tighten-only, like every strategy); not a NOISE parameter

    @model_validator(mode="after")
    def _lock_valid(self) -> NoiseCfg:
        if any(d < 0 or d > 4 for d in self.skip_weekdays):
            raise ValueError("noise_cfg.skip_weekdays: use 0 (Mon) … 4 (Fri)")
        if (self.profit_lock_trigger_pts is None) != (self.profit_lock_pts is None):
            raise ValueError("noise profit lock: profit_lock_trigger_pts and profit_lock_pts go together")
        locked = self.profit_lock_trigger_pts is not None and self.profit_lock_pts is not None
        if locked and not (D(0) <= (self.profit_lock_pts or D(0)) < (self.profit_lock_trigger_pts or D(0))):
            raise ValueError("noise profit lock: 0 ≤ profit_lock_pts < profit_lock_trigger_pts")
        alt = self.profit_lock_trigger_alt_pts
        if alt is not None and (self.profit_lock_pts is None or alt <= self.profit_lock_pts):
            raise ValueError("noise profit lock: profit_lock_trigger_alt_pts needs profit_lock_pts and must exceed it")
        return self


PATH_ZONES = ("INSIDE", "L1", "AVR-", "AVR", "AVR+", "MAX")  # D101: Asia range + daily ATR(20) zones, in order


class ArModelCfg(_M):
    """D101 (D100: the AR Model is the MAIN Order Flow source, docs/results/session18/order_flow/AR_MODEL_RULES.md):
    ENVIRONMENT → LOCATION → PATH → CONFIRMATION gates on every ORDER_FLOW alert (engine/order_flow.check_ar).
    UNVERIFIED (no tick-data test) — these only ever REMOVE trades; the validators refuse anything looser than the
    teacher's rules (fib zone inside 0.5–0.886, compression never allowed, path block at MAX or tighter)."""

    required: bool = True  # an alert WITHOUT the AR fields (pre-D101 indicator) → OF_NO_CONFIRM
    # ENVIRONMENT + CONFIRMATION are always on. LOCATION and PATH are separate switches: the session-18 AR study
    # (docs/results/session18/ar_model/RESULTS.md, ESTIMATED delta) found they did not help on bar data; real delta
    # may change that. ON by default = the teacher's full model (they only ever remove trades).
    location_filter: bool = True
    path_filter: bool = True
    allowed_envs: list[Literal["EXPANSION", "ROTATION"]] = ["EXPANSION", "ROTATION"]  # COMPRESSION: never (type)
    fib_min: D = D("0.705")  # retracement depth of the swing range (bias side) — focus zone 0.705–0.886
    fib_max: D = D("0.886")  # a close beyond 0.886 invalidates the reversal idea
    value_side: Literal["OUTSIDE_VALUE", "NOT_OPPOSITE"] = "OUTSIDE_VALUE"  # LONG below VAL / SHORT above VAH
    path_block_zone: Literal["L1", "AVR-", "AVR", "AVR+", "MAX"] = "MAX"  # at/beyond this zone WITH the move → skip
    # D247: confirmation and pullback are 5-minute candles → the entry closes 5 (next) or 10 minutes after the confirm
    confirm_max_age_min: int = Field(default=10, ge=1, le=15)
    location_mode: Literal["ANY", "ALL"] = "ANY"  # D247: ANY one of fib zone / outside value / key level
    require_real_delta: bool = False  # True → delta_source "est" alerts are skipped (OF_DELTA_ESTIMATED)
    # D253 switch, default OFF: no trade against the closed 4h structure (OF_HTF_AGAINST). It cut measured profit in the
    # replay, so a 4h against the trade only keeps it from being A+
    htf_filter: bool = False
    trail_candle_min: Literal[5, 15] = 5  # trail behind the last closed 5m (or 15m) candle — ratchet only
    be_after_r: D = D("1.0")  # break-even once follow-through reaches this many R

    @model_validator(mode="after")
    def _check(self) -> ArModelCfg:
        if not self.allowed_envs or len(set(self.allowed_envs)) != len(self.allowed_envs):
            raise ValueError("order_flow.ar: allowed_envs needs EXPANSION and/or ROTATION, no duplicates")
        if not (D("0.5") <= self.fib_min < self.fib_max <= D("0.886")):
            raise ValueError("order_flow.ar: 0.5 ≤ fib_min < fib_max ≤ 0.886 (AR Model location zone)")
        if not (D("0.25") <= self.be_after_r <= D("3")):
            raise ValueError("order_flow.ar: be_after_r within 0.25–3 R")
        return self


class CasperCfg(_M):
    """D108 (user 2026-11-11 "implement 1st transcript knowledge too"): Casper / Jesse Rogers 4h order-flow course
    (docs/results/session18/order_flow/TEACHER_RULES_4H.md) as REFINEMENTS of the AR Model (D100: never override it).
    Each rule is its own switch (engine/order_flow.check_casper, codes OF_CASPER_<RULE>). UNVERIFIED. ON by default
    only where it simply tightens an AR definition; new filters default OFF. Validators refuse anything looser."""

    # "price confirms order flow": the entry candle closes away from the trapped side (LONG upper part, SHORT lower)
    price_confirms: bool = True
    close_pos_min: D = D("0.5")  # close location in the entry candle range on the trade side (0.5 = favourable half)
    # aggression = a REAL stack: a STACKED_IMBALANCE alert needs ≥ min_stacked diagonal imbalances in a row
    stacked_definition: bool = True
    min_stacked: int = Field(default=3, ge=3, le=6)
    # CVD confirmation: the other side gets a return — CVD over the last bars moves in the trade direction
    cvd_confirm: bool = False
    # CONDITION: RTH open vs the PRIOR RTH value area (above = bullish lean, below = bearish); no trade against it
    condition: bool = False
    inside_value_ok: bool = True  # open inside prior value = no lean → both sides allowed
    # no-trade: levels bunched (prior RTH value area narrower than min_va_width_atr × daily ATR(20)) = flat day
    bunched: bool = False
    min_va_width_atr: D = D("0.25")
    # stop never ON a round number: push it round_buffer_ticks beyond a nearby round level (plan re-checked)
    round_stop: bool = False
    round_buffer_ticks: int = Field(default=2, ge=1, le=3)
    round_step: dict[Literal["MNQ", "MGC"], D] = {"MNQ": D("50"), "MGC": D("5")}

    @model_validator(mode="after")
    def _check(self) -> CasperCfg:
        if not (D("0.5") <= self.close_pos_min <= D("0.9")):
            raise ValueError("order_flow.casper: 0.5 ≤ close_pos_min ≤ 0.9")
        if not (D("0.05") <= self.min_va_width_atr <= D("1")):
            raise ValueError("order_flow.casper: min_va_width_atr within 0.05–1 daily ATR")
        if any(v <= 0 for v in self.round_step.values()):
            raise ValueError("order_flow.casper: round_step must be > 0")
        return self


class OfAPlusCfg(_M):
    """D253 (user 2026-12-28): a bigger size row for an "A+ setup". The definition is OURS and UNVERIFIED
    (engine/order_flow.grade): real delta, 1h structure with the trade, 4h not against it, min_locations of
    fib / outside value / key level, room left on the path, absorption or delta flip. Every size cap still applies."""

    enabled: bool = False
    contracts: int = Field(default=1, ge=1)
    max_loss_usd: Decimal | None = Field(default=None, gt=0)
    min_locations: int = Field(default=2, ge=2, le=3)
    path_max_zone: Literal["INSIDE", "L1", "AVR-", "AVR", "AVR+"] = "AVR"


class OfLondonCfg(_M):
    """D253 (user 2026-12-28): Order Flow entries in the London session. UNVERIFIED (33 replayed trades, estimated
    delta). Same gates, sizes, stop, exits and shared day limits as the day session."""

    enabled: bool = False
    symbols: list[Literal["MNQ", "MGC"]] = ["MGC"]
    window: tuple[str, str] = ("03:00", "09:30")  # ET; must end before the day session starts
    gold: bool = True  # D257 switch (Order Flow card): False = MGC does not trade London, MNQ still may
    max_trades: int | None = Field(default=None, ge=1, le=10)  # D267: most trades placed in London a day (None = no own cap)


class OfFastCfg(_M):
    """D253 (user 2026-12-28): the "Fast" size of the Order Flow card, EVAL accounts only. UNVERIFIED. The $ cap sizes
    the trade (stop distance), `contracts` is the most micros it may use; every other check still shrinks or skips."""

    contracts: int = Field(ge=1)
    max_loss_usd: Decimal = Field(gt=0)
    a_plus_max_loss_usd: Decimal = Field(gt=0)


class OrderFlowCfg(_M):
    """D95 (user button, 2026-11-11): order-flow signals from pine/Paytience_OrderFlow.pine (ORDER_FLOW webhook
    alerts) — UNVERIFIED (no order-flow backtest: no tick data); D102: not forced paper-only (contracts stay 1).
    D101: rebuilt around the AR Model (`ar`)."""

    # D96 (user 2026-11-11, override of D55 for Order Flow ONLY): the markets Order Flow may trade. MGC here is a
    # per-strategy switch — the global instruments.MGC.enabled stays false, so every other strategy keeps MGC off.
    instruments: list[Literal["MNQ", "MGC"]] = ["MNQ"]
    buffer_ticks: int = Field(default=1, ge=1, le=20)  # stop this many ticks beyond the defended level
    rr: D = D("2.0")  # target = 2R
    rr_min: D = D("1.5")  # firm floor (D49): config refuses lower
    min_risk_ticks: int = Field(default=8, ge=1)
    max_risk_ticks: int = Field(default=240, ge=1)  # D247: ~50-60 pt MNQ stop beyond a 5m absorption
    max_loss_usd: Decimal | None = Field(default=None, gt=0)  # D248: most one order-flow trade may lose
    max_risk_ticks_mgc: int = Field(default=120, ge=1)  # D247: gold ticks are twice the dollars of MNQ
    max_per_day: int = Field(default=4, ge=1, le=10)  # a cap, never a target
    stop_after_wins: int | None = Field(default=None, ge=1, le=10)  # D268: wins in a row that end the day (None = off)
    entry_cutoff: str = "11:00"  # D247: no new entries after this ET time ("" = no cutoff)
    # D253 (user 2026-12-28): Order Flow's own entry hours (ET); None = the market's hours (lunch excluded)
    entry_windows: list[tuple[str, str]] | None = None
    london: OfLondonCfg = OfLondonCfg()  # D253: London session (OFF unless the plan file has it)
    # D257 (user 2026-12-28) switch "Creamer's hours only": entries only in his_window, London off while it is on
    his_hours: bool = False
    his_window: tuple[str, str] = ("09:30", "11:00")  # ET, his first 90 minutes of New York
    fast: OfFastCfg | None = None  # D253: Fast size row of this plan; None = the switch does nothing
    fast_on: bool = False  # My Settings switch (Order Flow card), default OFF
    # D266 (user 2026-12-29): the "Medium" size between Normal and Fast, EVAL accounts only; None = not in this plan
    medium: OfFastCfg | None = None
    medium_on: bool = False  # My Settings switch, default OFF; with Fast also saved ON the smaller one (Medium) counts
    # D253 (user 2026-12-28, 100K: $1,100 / $500): one step smaller per FULL step lost from the max loss limit,
    # nothing in between; no new order-flow entry with less than stop_cushion_usd left. None = the old brake and floor.
    loss_step_usd: Decimal | None = Field(default=None, gt=0)
    stop_cushion_usd: Decimal | None = Field(default=None, gt=0)
    # D115 (user 2026-11-11): per-plan size CAP (config/rules/*.yaml; 25K = 1 micro). Risk-based: the trade gets
    # min(contracts, floor(max_risk_usd / per-contract risk at its own ATR/absorption stop)); 0 → STOP_TOO_WIDE.
    contracts: int = Field(default=1, ge=1)
    max_risk_usd: D | None = Field(default=None, gt=D(0))
    brake_below: D = Field(default=D("0.5"), gt=D(0), le=D(1))  # 1 micro while cushion < brake_below × MLL
    paper_only: bool = False  # D102 (user 2026-11-11): no strategy is forced paper-only; live gates unchanged
    flat_at: str = "16:00"  # D96: an open order-flow position is flattened at this ET time (before the global flat)
    ar: ArModelCfg = ArModelCfg()  # D101: AR Model layers
    a_plus: OfAPlusCfg = OfAPlusCfg()  # D253: size row of an A+ setup (OFF unless the plan file has one)
    casper: CasperCfg = CasperCfg()  # D108: Casper 4h course refinements (each a switch)
    # D109 (user 2026-11-11): TradingAgents as an ADVISOR for Order Flow (Order Flow page toggle, default OFF). The
    # existing bias job runs ta_advisor_lead_min before the earliest Order Flow entry window start (ET). Advisory only:
    # an opposite ORDER_FLOW signal is annotated + warned; it is skipped (OF_TA_DISAGREES) only when
    # ta_advisor_blocks is true AND the AI-accuracy ledger has proven the call (ai_gate_min_accuracy).
    ta_advisor: bool = False
    ta_advisor_blocks: bool = False
    ta_advisor_lead_min: int = Field(default=60, ge=15, le=240)
    # D160 (user 2026-11-22): AR Model beside NOISE — AR signals go to a DIFFERENT free account than any open position
    # (one free account per trade, never copy trading) or wait; opposite side stays skipped (hedge lock). Default OFF.
    ar_side_by_side: bool = False

    @model_validator(mode="after")
    def _check(self) -> OrderFlowCfg:
        if not self.instruments or len(set(self.instruments)) != len(self.instruments):
            raise ValueError("order_flow: instruments needs MNQ and/or MGC, no duplicates")
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", self.flat_at):
            raise ValueError("order_flow: flat_at is HH:MM")
        if self.rr_min < D("1.5") or self.rr < self.rr_min:
            raise ValueError("order_flow: rr_min ≥ 1.5 and rr ≥ rr_min")
        ap = self.a_plus
        if ap.enabled and (self.max_loss_usd is None or ap.max_loss_usd is None or ap.contracts < self.contracts):
            raise ValueError("order_flow.a_plus: needs its own and the standard max_loss_usd, contracts ≥ standard")
        if self.min_risk_ticks > self.max_risk_ticks:
            raise ValueError("order_flow: min_risk_ticks ≤ max_risk_ticks")
        if self.entry_cutoff and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", self.entry_cutoff):
            raise ValueError("order_flow: entry_cutoff is HH:MM or empty")
        for a, b in self.entry_windows or []:
            if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x) for x in (a, b)) or not a < b <= self.flat_at:
                raise ValueError("order_flow: entry_windows are HH:MM, start < end ≤ flat_at")
        if self.london.enabled:
            a, b = self.london.window
            first = min((x for x, _ in self.entry_windows or []), default=None)
            if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x) for x in (a, b)) or not a < b:
                raise ValueError("order_flow.london: window is HH:MM, start < end")
            if first is None or b > first:
                raise ValueError("order_flow.london: the window ends by the first entry_windows start")
        a, b = self.his_window
        if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x) for x in (a, b)) or not a < b <= self.flat_at:
            raise ValueError("order_flow: his_window is HH:MM, start < end ≤ flat_at")
        for name, f in (("fast", self.fast), ("medium", self.medium)):
            if f is not None and (
                self.max_loss_usd is None
                or f.contracts < max(self.contracts, ap.contracts if ap.enabled else 1)
                or f.max_loss_usd < self.max_loss_usd
                or f.a_plus_max_loss_usd < max(f.max_loss_usd, ap.max_loss_usd or D(0))
            ):
                raise ValueError(f"order_flow.{name}: never below the normal rows, A+ never below its standard")
        f, m = self.fast, self.medium
        if m is not None and (
            f is None
            or m.contracts > f.contracts
            or m.max_loss_usd > f.max_loss_usd
            or m.a_plus_max_loss_usd > f.a_plus_max_loss_usd
        ):
            raise ValueError("order_flow.medium: never above the fast row")
        if (self.loss_step_usd is None) != (self.stop_cushion_usd is None):
            raise ValueError("order_flow: loss_step_usd and stop_cushion_usd go together")
        return self

    @property
    def london_on(self) -> bool:
        return any(self._in_london(s) for s in self.instruments)

    @property
    def london_symbols(self) -> list[str]:
        """The markets London may trade: the plan's list without gold when its switch is off (D257)."""
        lon = self.london
        return [s for s in lon.symbols if s in self.instruments and (lon.gold or s != "MGC")]

    def _in_london(self, symbol: str) -> bool:
        return self.london.enabled and not self.his_hours and symbol in self.london_symbols

    def windows_for(self, symbol: str) -> list[tuple[str, str]] | None:
        """This market's entry hours (None = the market's own): London first when it is on for the symbol."""
        if self.his_hours:
            return [self.his_window]
        lon = self.london
        extra = [lon.window] if self._in_london(symbol) else []
        return [*extra, *self.entry_windows] if self.entry_windows else None

    def session_of(self, symbol: str, hhmm: str) -> str:
        """LONDON | DAY for an entry at HH:MM ET."""
        lon = self.london
        return "LONDON" if self._in_london(symbol) and lon.window[0] <= hhmm < lon.window[1] else "DAY"

    @property
    def medium_active(self) -> bool:
        return self.medium is not None and self.medium_on

    @property
    def fast_active(self) -> bool:
        """Never together with Medium: the smaller size wins (D266)."""
        return self.fast is not None and self.fast_on and not self.medium_active

    def size_row(self, grade: str | None, stage: str | None = None) -> tuple[int, Decimal | None]:
        """(most contracts, most one trade may lose) for a signal's stored grade; anything but "A+" = the standard row.
        The Medium (D266) and Fast rows count on EVAL accounts only."""
        a_plus = self.a_plus.enabled and grade == "A+"
        big = self.medium if self.medium_active else self.fast if self.fast_active else None
        if big is not None and stage == "EVAL":
            return big.contracts, big.a_plus_max_loss_usd if a_plus else big.max_loss_usd
        if a_plus:
            return self.a_plus.contracts, self.a_plus.max_loss_usd
        return self.contracts, self.max_loss_usd


class AiBiasCfg(_M):
    """RETIRED (D252): the D56 "AI only" button can never be on; the fields stay for old stored settings."""

    symbol: str = "MNQ"
    entry_time: str = "09:31"  # decided on the close of the first RTH minute bar (≈ the 09:30 open)
    stop_pct: D = D("0.005")  # 0.5% of price (≈ $276 per micro): 1% was break-even even with perfect calls
    take_profit_pct: D = D("0.10")  # far safety target; the 16:00 flat exits
    flat_at: str = "16:00"
    # D115: per-plan size (config/rules/*.yaml; 25K = 1) + per-trade $ budget at the 0.5% stop (smaller fit → fewer)
    contracts: int = Field(default=1, ge=1)
    max_risk_usd: D | None = Field(default=None, gt=D(0))
    brake_below: D = Field(default=D("0.5"), gt=D(0), le=D(1))  # 1 micro while cushion < brake_below × MLL
    paper_only: bool = False  # D102 (user 2026-11-11): no strategy is forced paper-only; live gates unchanged


class AiDuoCfg(_M):
    """D252: the SECOND MAIN strategy "TradingAgents" (key strategy.ai_duo kept from D83). Side, entry zone,
    invalidation (stop) and target come ONLY from the TradingAgents research setup, for MNQ and MGC; no setup = no
    trade. 1 micro, one trade per market per day, default OFF, UNVERIFIED (not back-testable)."""

    markets: list[Literal["MNQ", "MGC"]] = ["MNQ", "MGC"]  # each market decides once a day (own AI proxy: QQQ / GLD)
    # entry window per market, ET (D86). The last 1-minute close in the window ends the day (NO_ENTRY_IN_ZONE).
    windows: dict[Literal["MNQ", "MGC"], tuple[str, str]] = {"MGC": ("09:36", "11:30"), "MNQ": ("09:36", "11:30")}
    # per-market account (Account.id; max 1 position per account stays): MGC and MNQ may run on different accounts.
    # A market without an entry uses any selected/armed account not assigned to the other market.
    accounts: dict[Literal["MNQ", "MGC"], int | None] = {}
    excluded: list[tuple[str, str]] = [("09:30", "09:35")]  # no bar touching these minutes may trigger (D11)
    rr_min: D = D("1.5")  # firm floor (CLAUDE.md D49): config refuses lower
    flat_at: str = "16:00"
    contracts: int = 1  # micros per trade on every account except the big (150K) ones below
    paper_only: bool = False  # D252 (user 2026-12-25): live-capable; every live gate still applies
    # D85 (user 2026-11-10): total risk per trade (stop distance × qty + fees + slippage), all account sizes
    max_risk_usd: D = D("250")
    # D85 (user-approved override of "max 1 open position per account", AI Duo on accounts ≥ big_account_size ONLY):
    # up to max_open_positions positions at once and max_qty micros per trade (a CAP: sizing still comes from the risk
    # engine + max_risk_usd + the aggregate DLL/MLL check). Every other account stays at 1 position / `contracts`.
    big_account_size: D = D("150000")
    max_open_positions: int = 1  # D252: one position
    max_qty: int = 1  # D252: 1 micro
    brake_below: D = D("0.5")  # cushion brake: 1 micro while (equity − MLL) < brake_below × the account's loss limit
    # D85 trade management (reuses the guard's BE price, the lock rule and the runner trail; ratchet only):
    be_r: D = D("1.0")  # break-even (+ fee cover) once +1R
    trail_start_r: D = D("1.5")
    trail_r: D = D("1.0")
    # profit lock per market, points: (trigger, lock) — once +trigger pts the stop moves to entry +lock pts, or to the
    # AI setup's own lock level when it gave one. User 2026-11-10: MNQ +100 → +50 (NOISE keeps its tested +100 → +10).
    lock_pts: dict[Literal["MNQ", "MGC"], tuple[D, D]] = {"MNQ": (D(100), D(50))}
    # step trail per market, ticks: (step, raise) — for every `step` ticks of open profit the stop is raised by `raise`
    # ticks above the ORIGINAL stop (ratchet only, never through the market). User-set 2026-11-10 (D85 addendum):
    # MGC 60 → 20. A market with a step trail does not use lock_pts; the AI setup's own level still replaces it.
    step_trail: dict[Literal["MNQ", "MGC"], tuple[int, int]] = {"MGC": (60, 20)}

    @model_validator(mode="after")
    def _valid(self) -> AiDuoCfg:
        if self.max_risk_usd <= 0 or self.max_open_positions < 1 or self.max_qty < 1 or self.big_account_size <= 0:
            raise ValueError("ai_duo: max_risk_usd > 0, max_open_positions ≥ 1, max_qty ≥ 1, big_account_size > 0")
        if not (D(0) < self.brake_below <= D(1)):
            raise ValueError("ai_duo: 0 < brake_below ≤ 1")
        if self.be_r <= 0 or any(not (D(0) <= lock < trig) for trig, lock in self.lock_pts.values()):
            raise ValueError("ai_duo: be_r > 0 and each lock_pts needs 0 ≤ lock < trigger")
        if any(m not in self.lock_pts and m not in self.step_trail for m in self.markets):
            raise ValueError("ai_duo: every market needs lock_pts or step_trail")
        if any(not (0 < raise_ticks <= step) for step, raise_ticks in self.step_trail.values()):
            raise ValueError("ai_duo: step_trail needs 0 < raise_ticks ≤ step_ticks")
        if self.trail_start_r <= 0 or self.trail_r <= 0:
            raise ValueError("ai_duo: trail_start_r and trail_r > 0")
        if self.rr_min < D("1.5"):
            raise ValueError("ai_duo: rr_min ≥ 1.5")
        if self.contracts < 1:
            raise ValueError("ai_duo: contracts ≥ 1")
        if not self.markets or len(set(self.markets)) != len(self.markets):
            raise ValueError("ai_duo: markets needs MNQ and/or MGC, no duplicates")
        times = [self.flat_at, *(x for w in self.excluded for x in w), *(x for w in self.windows.values() for x in w)]
        if any(not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x) for x in times):
            raise ValueError("ai_duo: times are HH:MM")
        if any(a >= b for a, b in self.windows.values()):
            raise ValueError("ai_duo: each window starts before it ends")
        if any(m not in self.windows for m in self.markets):
            raise ValueError("ai_duo: every market needs a window")
        if any(i is not None and i < 1 for i in self.accounts.values()):
            raise ValueError("ai_duo: account ids are positive")
        return self

    def window_for(self, symbol: str) -> tuple[str, str]:
        return self.windows[symbol]  # type: ignore[index]


class TaMgcCfg(_M):
    """D84 / D252: TradingAgents research → one structured setup per market per day (side, confidence, entry zone,
    invalidation, target, valid-until, reasons). The proxy ETF is the instrument's bias_proxy; levels must be in the
    FUTURES price. §7 plan builder: rr floor from trade_plan.rr_min (≥ 1.5R), cap trade_plan.rr_max."""

    research_at: str = "02:45"  # ET, weekdays, once a day per market (retried every 30 min until the window ends)
    # D252: a setup level further than this fraction from the live futures price is refused (SETUP_PRICE_MISMATCH):
    # ETF prices (QQQ / GLD) can never be traded
    max_price_gap_pct: D = Field(default=D("0.03"), gt=D(0), le=D("0.10"))
    min_confidence: int = 55  # setup confidence needed (TradingAgents' own number)
    stop_buffer_ticks: int = 4
    rr_preferred: D = D("2.0")

    @model_validator(mode="after")
    def _valid(self) -> TaMgcCfg:
        if self.rr_preferred < D("1.5") or self.stop_buffer_ticks < 0 or not 0 <= self.min_confidence <= 100:
            raise ValueError("ta_mgc: rr_preferred ≥ 1.5, stop_buffer_ticks ≥ 0, min_confidence 0-100")
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", self.research_at):
            raise ValueError("ta_mgc: research_at is HH:MM")
        return self


class PmFadeCfg(_M):
    """D58 (user 2026-11-09): afternoon VWAP-band fade on MNQ, ONLY when NOISE has not traded today; paper first.
    Rules (docs/results/session10/five_year/stops_250.py, 5y with NOISE: pass 66% / bust 32%): on each 1-minute close
    from 13:01 to 15:29 ET, sd = population std of (close − VWAP) over today's RTH bars so far; close > VWAP + band·sd →
    SHORT, close < VWAP − band·sd → LONG, at market; target = VWAP at the signal; fixed $ stop; flat 15:55; 1 per day;
    skip when the target is < min_target_ticks away. Research fills at the next bar open (≈ the signal close)."""

    symbol: str = "MNQ"
    first_signal: str = "13:01"  # close time of the first bar that may signal (bar opening 13:00)
    last_signal: str = "15:29"
    band_sd: D = D("2.0")
    stop_usd: D = D("250")
    min_target_ticks: int = 4
    flat_at: str = "15:55"
    contracts: int = Field(default=1, ge=1)  # D115: fallback when the plan has no size_table (Daily 25K)
    paper_only: bool = False  # D102 (user 2026-11-11): no strategy is forced paper-only; live gates unchanged
    # D132 / I3 (user 2026-11-12): Strategy-page toggle "Afternoon fade off during evaluations" — EVAL-stage accounts
    # skip PM_FADE (FADE_OFF_IN_EVAL); FUNDED/LIVE keep it. Default ON: session-20 shipped-config backtest
    # (docs/results/session19/shipped_config.md) NOISE C + Mondays off WITHOUT the fade passes more Pro 25K evals
    # (7.5 yr 72/28 vs 68/32, IS 75/25 vs 66/34; only the last 12 months favour the fade 67/33 vs 72/28).
    eval_off: bool = True


class JjSessionCfg(_M):
    """One JJ session open (docs/JJ_FPT_RULES.md #3–#5, #12, #13, #19). Times are ET, the opening candle's open."""

    name: Literal["NY", "NY_PM", "6PM", "ASIA"]
    open: str
    enabled: bool = False


class JjFptCfg(_M):
    """JJ F.P.T STRAT (user 2026-11-14): JJ's Fair Pricing Theory exactly as his transcripts state it
    (docs/JJ_FPT_RULES.md; engine/jj_fpt.py). Numbers are his; default OFF; UNVERIFIED until back-tested."""

    symbol: str = "MNQ"  # #1 NASDAQ futures (MNQ micros, NQ points)
    sessions: list[JjSessionCfg] = [
        JjSessionCfg(name="NY", open="09:30", enabled=True),  # #4 the main session
        JjSessionCfg(name="NY_PM", open="14:00", enabled=False),  # #5 / #13
        JjSessionCfg(name="6PM", open="18:00", enabled=False),  # #5 / #19 (overnight: off — intraday-only app)
        JjSessionCfg(name="ASIA", open="20:00", enabled=False),  # #5 / #12 (overnight: off)
    ]
    news_session: bool = True  # #8: 08:30 red-folder news → revert to the pre-news price until 09:30
    news_time: str = "08:30"
    window_minutes: int = Field(default=90, ge=10, le=240)  # #3 first 90 minutes
    continuation_minutes: int = Field(default=5, ge=1, le=15)  # #3 / #17
    extend_under_trades: int = Field(default=0, ge=0, le=50)  # #6 (0 = off): keep going while fewer trades
    extend_minutes: int = Field(default=30, ge=0, le=120)
    base_stop_pts: D = D("25")  # #18 / #25
    base_target_pts: D = D("38")
    big_open_body_pts: D = D("25")  # #18
    big_stop_pts: D = D("50")
    big_target_pts: D = D("76")
    room_full_min_pts: D = D("30")  # #25
    small_room_tier: bool = True  # #25 (V2; conflicts with V4 "never < 25 pt in NY" — see the rule sheet)
    room_small_min_pts: D = D("15")
    small_stop_pts: D = D("12.5")
    small_target_pts: D = D("19")
    bos_only_after_losses: int = Field(default=2, ge=1, le=10)  # #26
    stop_after_losses: int = Field(default=3, ge=1, le=10)  # #27
    adapt_fair_price: bool = True  # #10
    adjust_min_pts: D = D("25")  # a break away from fair this far beyond it moves fair (one base stop)
    consolidation_bars: int = Field(default=10, ge=3, le=60)  # "the most recent consolidation" = the bars before
    wick_rejection_filter: bool = True  # #16
    htf_filter: bool = True  # #15
    htf_hours: int = Field(default=12, ge=6, le=12)  # #15 "previous 6 to 12 hours"
    combine_candles: int = Field(default=1, ge=1, le=3)  # #22 discretion (1 = off)
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # #29 $500 of $2,000
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))  # D143: share of the DLL left that 3 losses may use
    funded_bos_only: bool = True  # #31
    one_account_per_trade: bool = True  # #30 never copy trade
    paper_only: bool = False

    @model_validator(mode="after")
    def _check(self) -> JjFptCfg:
        for p in (self.base_stop_pts, self.big_stop_pts, self.small_stop_pts):
            if p <= 0:
                raise ValueError("jj_fpt_cfg: stops > 0")
        if not (self.room_small_min_pts < self.room_full_min_pts):
            raise ValueError("jj_fpt_cfg: room_small_min_pts < room_full_min_pts")
        if self.continuation_minutes >= self.window_minutes:
            raise ValueError("jj_fpt_cfg: continuation_minutes < window_minutes")
        names = [x.name for x in self.sessions]
        if len(names) != len(set(names)):
            raise ValueError("jj_fpt_cfg: one entry per session")
        return self


class GalaPaCfg(_M):
    """GALA PRICE ACTION (D144, user 2026-11-16): built ONLY from docs/GALA_RULES.md (engine/gala_pa.py).
    Fields marked `# not from the video` are the sheet's [GAP] defaults — never tune them to flatter a backtest."""

    symbol: str = "MNQ"
    pivot_lookback: int = Field(default=3, ge=1, le=10)  # A4 [GAP] 3-bar body pivot  # not from the video
    trend_swing_lookback: int = Field(default=2, ge=1, le=10)  # A2 swing size  # not from the video
    history_sessions: int = Field(default=5, ge=1, le=30)  # A1 hourly chart span  # not from the video
    use_open_level: bool = False  # A5 day's open as a level (lower confidence)  # not from the video (default)
    skip_first_minutes: int = Field(default=5, ge=0, le=30)  # B1
    window_start: str = "09:35"  # B2 [GAP]  # not from the video
    window_end: str = "12:30"  # B2 [GAP] D153 (user): was 10:35 "about one hour"  # not from the video
    max_wick_through_pts: D = Field(default=D("10"), gt=D(0))  # C2 [GAP] "slightly"  # not from the video
    hammer_wick_body_mult: D = Field(default=D("2"), gt=D(0))  # C4 "big wick"  # not from the video
    max_retest_bars: int = Field(default=6, ge=1, le=24)  # C5 [GAP]  # not from the video
    bounce_candles: int = Field(default=2, ge=2, le=3)  # C7 / C8 "2–3 candles"
    stop_buffer_ticks: int = Field(default=1, ge=0, le=20)  # D1 "a pixel past"  # not from the video
    target_r: D = Field(default=D("2"), ge=D("1.5"), le=D("3"))  # D3 2R
    max_hold_minutes: int = Field(default=60, ge=5, le=390)  # B2 / D6 about an hour
    max_attempts_per_setup: int = Field(default=2, ge=1, le=2)  # E1
    max_trades_per_day: int = Field(default=3, ge=1, le=3)  # E2 [GAP] 2–3
    stop_after_win: bool = True  # E3
    skip_news_first_hour: bool = True  # A9
    trim_at_target: bool = True  # D4/D5 (D152): 2+ micros → ceil(n/2) off at 2R, the runner trails candle by candle
    runner_trail_after_entry: bool = False  # D5 [GAP] False = stop moving once above entry  # not from the video
    runner_target_r: D = Field(default=D("4"), gt=D("2"), le=D("10"))  # D6 [GAP] runner target  # not from the video
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # Lucid fit (D144)  # not from the video
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))  # Lucid fit: share of the DLL left 3 losses may use
    one_account_per_trade: bool = True  # D144: one free account per trade, no copy trading
    paper_only: bool = False

    @model_validator(mode="after")
    def _check(self) -> GalaPaCfg:
        h0, m0 = (int(x) for x in self.window_start.split(":"))
        h1, m1 = (int(x) for x in self.window_end.split(":"))
        if not (9 * 60 + 30 <= h0 * 60 + m0 < h1 * 60 + m1 <= 16 * 60):
            raise ValueError("gala_pa_cfg: 09:30 <= window_start < window_end <= 16:00")
        if self.runner_target_r <= self.target_r:
            raise ValueError("gala_pa_cfg: runner_target_r must be beyond target_r (the runner runs past the trim)")
        return self


class ContiOrbCfg(_M):
    """CONTI ORB (D146): opening range breakout from docs/CONTI_RULES.md part B only (engine/conti_orb.py)."""

    symbol: str = "MNQ"
    range_end: str = "10:00"  # B1 09:30–10:00
    last_entry: str = "15:00"  # [GAP]  # not from the video
    time_exit: str = "15:30"  # B6
    rr: D = D("1")  # B5 1 or 2 ([GAP] which: default 1, his worked example)
    max_trades_per_day: int = Field(default=1, ge=1, le=3)  # [GAP] the first breakout  # not from the video
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # Lucid fit  # not from the video
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))
    one_account_per_trade: bool = True
    paper_only: bool = False

    @model_validator(mode="after")
    def _check(self) -> ContiOrbCfg:
        if self.rr not in (D(1), D(2)):
            raise ValueError("conti_orb_cfg: rr must be 1 or 2 (B5)")
        if not (self.range_end < self.last_entry < self.time_exit <= "16:00"):
            raise ValueError("conti_orb_cfg: range_end < last_entry < time_exit <= 16:00")
        return self


class ContiVwapCfg(_M):
    """CONTI VWAP (D147): price vs the 09:30 VWAP, docs/CONTI_RULES.md part C only (engine/conti_vwap.py)."""

    symbol: str = "MNQ"
    window_end: str = "15:30"  # [GAP] 09:30–15:30, flat at 15:30  # not from the video
    emergency_stop_pts: D = Field(default=D("25"), gt=D(0))  # [GAP] Lucid needs a broker stop  # not from the video
    far_target_pts: D = Field(
        default=D("200"), gt=D(0)
    )  # safety bracket only; C5 VWAP cross exits  # not from the video
    max_losses_per_day: int = Field(default=3, ge=1, le=10)  # [GAP] Lucid sizing divisor  # not from the video
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # Lucid fit  # not from the video
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))
    one_account_per_trade: bool = True
    paper_only: bool = False


class Okala8020Cfg(_M):
    """OKALA 8020 (D145): NASDAQ 80/20 levels + structure from docs/OKALA_8020_RULES.md only (engine/okala_8020.py)."""

    symbol: str = "MNQ"
    entry_minutes: int = Field(default=3, ge=1, le=5)  # B1 [GAP] 200 s impossible from 1-min bars  # not from the video
    structure_minutes: int = Field(default=10, ge=10, le=10)  # B1 10-minute chart
    windows: list[str] = ["09:30-11:30"]  # B3 [GAP] NY open, lunch 11:30–13:30 out  # not from the video
    stop_pts: D = D("10")  # C1 always 10
    tp1_pts: D = Field(default=D("15"), ge=D("12"), le=D("15"))  # C2 15 (12–15)
    be_cover_pts: D = D("1")  # C3 a point beyond entry
    runner_target_pts: D = Field(default=D("30"), gt=D("15"))  # C4/C5 [GAP] no fixed TP2  # not from the video
    level_tap_tol_pts: D = D("0.25")  # A4 "19.75 counts"
    level_through_pts: D = D("3")  # A4 "23 for the 20 level"
    reaction_pts: D = Field(default=D("5"), gt=D(0))  # A3 [GAP] instant reaction size  # not from the video
    strong_move_pts: D = Field(default=D("100"), gt=D(0))  # D1 [GAP] low end of 100–150  # not from the video
    strong_body_pts: D = Field(default=D("10"), gt=D(0))  # D3/D4 [GAP] "strong candle"  # not from the video
    wick_body_mult: D = Field(default=D("2"), gt=D(0))  # D1 [GAP] long wick / short body  # not from the video
    cross_tol_pts: D = Field(default=D("2"), ge=D(0))  # D4 [GAP] cross band  # not from the video
    cross_max_bars: int = Field(default=10, ge=2, le=40)  # D4 [GAP]  # not from the video
    no_wick_ticks: int = Field(default=2, ge=0, le=8)  # D5 [GAP] "no wick"  # not from the video
    setups: list[Literal["FORK", "CROSS", "LEVEL"]] = ["FORK", "CROSS", "LEVEL"]
    max_losses_per_day: int = Field(default=3, ge=1, le=10)  # [GAP] Lucid sizing divisor  # not from the video
    max_hold_minutes: int = Field(default=90, ge=10, le=390)  # [GAP]  # not from the video
    add_after_tp1: bool = True  # D145 [GAP] add only once the stop is at break even
    max_adds: int = Field(default=2, ge=0, le=4)  # D145 [GAP]  # not from the video
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # Lucid fit  # not from the video
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))
    one_account_per_trade: bool = True
    paper_only: bool = False


class BruniStructureCfg(_M):
    """BRUNI STRUCTURE (D148): docs/BRUNI_RULES.md only (engine/bruni_structure.py). The entry trigger is not shown in
    the video ([GAP] D); risk overlays F3 / F5 / F6 are OFF by default, tighten-only, BRUNI only. No Kelly, no VAM."""

    symbol: str = "MNQ"
    tf_minutes: int = Field(default=15, ge=15, le=15)  # A1 one time frame, 15 min (B7: zone on the same chart)
    history_sessions: int = Field(default=5, ge=1, le=30)  # [GAP] structure history  # not from the video
    swing_lookback: int = Field(default=2, ge=1, le=10)  # [GAP] swing size  # not from the video
    breakout_min_ticks: int = Field(default=4, ge=1, le=100)  # A2 [GAP] "a certain level"  # not from the video
    potential: Literal["FIB", "VALUE_AREA"] = "VALUE_AREA"  # A7 precise version (A6 = FIB)
    potential_fib: D = D("0.75")  # A6
    value_area_pct: D = D("0.7")  # A7 [GAP] standard 70% value area  # not from the video
    zone_candles: int = Field(default=3, ge=3, le=3)  # B2/B6 triple print
    zone_lookback: int = Field(default=12, ge=3, le=60)  # [GAP] how far back from the impulse  # not from the video
    wick_gap_min_pts: D | None = None  # C5 [GAP] OFF until measured in-sample (C4)
    stop_buffer_ticks: int = Field(default=2, ge=0, le=20)  # D [GAP]  # not from the video
    target_r: D = Field(default=D("2"), ge=D("1"), le=D("3"))  # E1/E2 optimal target, never above 1:3
    window_start: str = "09:30"  # D New York session only
    last_entry: str = "15:00"  # [GAP]  # not from the video
    time_exit: str = "15:45"  # [GAP] intraday only (Lucid)  # not from the video
    max_losses_per_day: int = Field(default=3, ge=1, le=10)  # [GAP] Lucid sizing divisor  # not from the video
    autocorr_sizing: bool = False  # F2/F3 overlay (tighten-only)
    autocorr_conditional_wr: D | None = None  # F2 in-sample win rate after a loss (points)
    autocorr_unconditional_wr: D | None = None  # F2 in-sample overall win rate (points)
    autocorr_cut: dict[str, D] = {
        "WEAK": D("0.75"),
        "SOLID": D("0.5"),
        "STRONG": D("0.25"),
    }  # [GAP]  # not from the video
    regime_flip: bool = False  # F6 overlay
    regime_bars: int = Field(default=20, ge=5, le=200)  # F6 [GAP] realized-vol proxy for GARCH  # not from the video
    regime_edges: list[D] = [D("5"), D("10"), D("20")]  # F6 [GAP] calm|middle|high|extreme  # not from the video
    regime_table: dict[str, Literal["NORMAL", "FLIP"]] = {}  # F6 stored in-sample result (empty = never flip)
    drawdown_shield: bool = False  # F5: one active account per week
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # F1 fixed risk / Lucid fit
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))
    one_account_per_trade: bool = True
    paper_only: bool = False


class CandaceIctCfg(_M):
    """CANDACE ICT SCALP (D149): docs/CANDACE_ICT_RULES.md only (engine/candace_ict.py). 1-minute bars only: the
    15 / 30-second charts, Asia range, midnight price and London cannot be tested with RTH-only history."""

    symbol: str = "MNQ"
    ny_window: str = "09:00-10:00"  # B2/B4 [GAP]  # not from the video
    london_window: str = "02:00-05:00"  # B1
    london: bool = False  # B1 London kill zone — OFF (untestable here)
    ny_max_stop_pts: D = D("40")  # D2 New York 30–40
    london_max_stop_pts: D = D("25")  # D2 London 20–25
    ny_max_hold_minutes: int = Field(default=15, ge=1, le=120)  # B2 "within about 15 minutes"
    london_max_hold_minutes: int = Field(default=30, ge=1, le=180)  # [GAP]  # not from the video
    eq_tol_ticks: int = Field(default=2, ge=0, le=20)  # A3 [GAP] "relative equal"  # not from the video
    swing_lookback: int = Field(default=2, ge=1, le=10)  # A3 [GAP]  # not from the video
    displacement_mult: D = Field(default=D("1.5"), gt=D(0))  # C5 [GAP]  # not from the video
    displacement_bars: int = Field(default=10, ge=3, le=60)  # C5 [GAP]  # not from the video
    fvg_lookback: int = Field(default=10, ge=2, le=60)  # C1 [GAP] run into the sweep  # not from the video
    ifvg_max_bars: int = Field(default=10, ge=1, le=60)  # [GAP]  # not from the video
    premium_pct: D = Field(default=D("0.5"), gt=D(0), lt=D(1))  # A2 [GAP] 50%  # not from the video
    range_bars: int = Field(default=60, ge=5, le=600)  # A2 [GAP] dealing range  # not from the video
    stop_buffer_ticks: int = Field(default=2, ge=0, le=20)  # D1 [GAP]  # not from the video
    min_rr: D = Field(default=D("2"), ge=D("2"), le=D("4"))  # D3 at least 1:2
    gap_level_tol_pts: D = Field(default=D("5"), ge=D(0))  # C8 [GAP]  # not from the video
    grade_a_min: int = Field(default=4, ge=2, le=6)  # E3 [GAP]  # not from the video
    grade_b_min: int = Field(default=3, ge=1, le=5)  # E3 [GAP]  # not from the video
    max_losses_per_day: int = Field(default=3, ge=1, le=10)  # F1 [GAP] Lucid sizing divisor  # not from the video
    keep_all_sweeps: bool = True  # D154 (user): every sweep followed on its own; False = D149 one-at-a-time
    risk_pct_of_drawdown: D = Field(default=D("0.25"), gt=D(0), le=D("0.5"))  # Lucid fit  # not from the video
    dll_use_pct: D = Field(default=D("0.9"), gt=D(0), le=D(1))
    one_account_per_trade: bool = True
    paper_only: bool = False


class LateDayCfg(_M):
    """D166 (user 2026-11-23) "late-day momentum" 3rd edge of the fast pass, from the new_edge study
    (docs/results/new_edge: lastmom239, MNQ 2021-10..2026-10, held-out 2024+ PF 1.12 — UNVERIFIED):
    the trend of the session so far (close of the `ref_close` bar vs the 09:30 open, at least `min_range_atr` x the
    average daily range of the last `atr_days` sessions) is followed at `entry_at` with a
    `stop_pts` hard stop; flat at `flat_at`. Size comes from the fast-pass cfg (`late_contracts` /
    `late_steps`), never from here.
    Changing these values is NOT verified."""

    symbol: str = "MNQ"
    ref_close: str = "13:30"  # close of the 13:29 bar (study index 239)
    entry_at: str = "15:00"  # decided on the bar closing here (study: open of the 15:00 bar)
    flat_at: str = "15:59"
    min_range_atr: D = Field(default=D("0.1"), ge=D(0))
    atr_days: int = Field(default=14, ge=3)
    min_history_days: int = Field(default=3, ge=1)
    stop_pts: D = Field(default=D(60), gt=D(0))
    target_r: D = Field(
        default=D(3), gt=D(0)
    )  # safety target only (the study has none; 3R = 180 pt is almost never hit)
    paper_only: bool = False


class MgcNoiseCandaceCfg(_M):
    """D165 (user 2026-11-23): NOISE + CANDACE on MGC (gold, METALS group) — the SAME engines as the MNQ cards,
    parameters
    from the 30-day Yahoo test (docs/results/yf30/RESULTS.md). UNVERIFIED: ~20 sessions, 2-minute continuous contracts.
    Fixed 1 micro; every Lucid check still only shrinks / skips. The bar-count CANDACE settings keep their defaults."""

    noise: NoiseCfg = NoiseCfg(symbol="MGC", skip_weekdays=[])
    candace: CandaceIctCfg = CandaceIctCfg(
        symbol="MGC",
        ny_window="08:20-11:00",
        ny_max_stop_pts=D("6"),
        ny_max_hold_minutes=30,
        gap_level_tol_pts=D("0.7"),
    )
    contracts: int = Field(default=1, ge=1, le=1)  # fixed 1 micro
    # D184 (user 2026-11-25): late-day momentum on MGC, same rules as the MNQ one, fixed 1 micro, UNVERIFIED: the yf30
    # test (23 trades, 8 pt stop scaled to price) gave PF 0.84, win 43.5 %, -$110 per micro. Runs only while the
    # late-day option (strategy.fast_pass_late_day) AND the MGC add-on are ON.
    late: LateDayCfg = LateDayCfg(symbol="MGC", stop_pts=D(8))


class EvalCapCfg(_M):
    """D133 / I1: the most micros an Evaluation-Mode size-table row may use (session-19 lowest bust)."""

    account_size: D
    max_contracts: int = Field(ge=1)


class FastPassStep(_M):
    """D161: one brake step: at / below (or strictly below, see FastPassCfg.brake_inclusive) `cushion_usd`."""

    cushion_usd: D = Field(gt=D(0))
    contracts: int = Field(ge=1)


class WithMgcCfg(_M):
    """D184 (user 2026-11-25): the MNQ starting sizes of this plan while the MGC add-on is ON (MGC itself is always
    1 / 1 / 1). No grow; the plan's brakes (steps) still shrink these, never raise them. Editable in the plan file."""

    noise_contracts: int = Field(ge=1)
    candace_contracts: int = Field(ge=1)
    late_contracts: int = Field(ge=1)


class FastPassCfg(_M):
    """D156/D157/D161 (user 2026-11-22) per-plan "fast pass": EVAL-stage accounts of size `account_size` only
    (risk/fast_pass.py). NOISE `noise_contracts` micros at a `noise_stop_usd` emergency stop per micro, CANDACE ICT a
    fixed `candace_contracts`. Brakes are LISTS of steps per strategy (`noise_steps`, `candace_steps`); the smallest
    applicable step wins (cushion <= step, < when brake_inclusive is false). The old single-step fields
    (`brake_cushion_usd` + `noise_brake_contracts` / `candace_brake_contracts`) still work and convert to one step.
    Every check runs after this (shrink / skip only)."""

    account_size: D = Field(gt=D(0))
    noise_contracts: int = Field(ge=1)
    noise_stop_usd: D = Field(gt=D(0))
    candace_contracts: int = Field(ge=1)
    brake_cushion_usd: D | None = Field(default=None, gt=D(0))
    brake_inclusive: bool = True
    noise_brake_contracts: int | None = Field(default=None, ge=1)
    candace_brake_contracts: int | None = Field(default=None, ge=1)
    noise_steps: tuple[FastPassStep, ...] = ()
    candace_steps: tuple[FastPassStep, ...] = ()
    # D162 (pass70 study): NOISE growth = +1 micro per `noise_grow_per` $ of cushion beyond the first (never above
    # `noise_max_contracts`; NOISE only, like the study), steps/brakes then cap it. `day_lock_pct`: EVAL day lock,
    # no new NOISE entry once today's profit >= x * the target still to earn at the session start (only ever skips).
    # `noise_lock_trigger_pts`: NOISE profit-lock trigger for these fast-pass accounts only (global default unchanged).
    noise_grow_per: D | None = Field(default=None, gt=D(0))
    noise_max_contracts: int | None = Field(default=None, ge=1)
    day_lock_pct: D | None = Field(default=None, gt=D(0), le=D(1))
    noise_lock_trigger_pts: D | None = Field(default=None, gt=D(0))
    # D163 (final_search study): CANDACE growth = +1 micro per `candace_grow_per` $ of cushion beyond the first, capped.
    candace_grow_per: D | None = Field(default=None, gt=D(0))
    candace_max_contracts: int | None = Field(default=None, ge=1)
    # D166 (final late-leg study, docs/results/new_edge/late_leg_sizes): 3rd edge "late-day momentum" micros, used only
    # while strategy.fast_pass_late_day is on. None = inert on this plan. `late_steps` cut it below a cushion (same
    # strictness as the other steps; contracts <= late_contracts, tighten-only).
    late_contracts: int | None = Field(default=None, ge=1)
    late_steps: tuple[FastPassStep, ...] = ()
    with_mgc: WithMgcCfg | None = None  # D184: sizes while the MGC add-on is ON (None = this plan keeps its own)

    @model_validator(mode="before")
    @classmethod
    def _convert_old(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        d = dict(data)
        cush = d.get("brake_cushion_usd")
        for steps, old in (("noise_steps", "noise_brake_contracts"), ("candace_steps", "candace_brake_contracts")):
            if not d.get(steps) and cush is not None and d.get(old) is not None:
                d[steps] = ({"cushion_usd": cush, "contracts": d[old]},)
        return d

    @model_validator(mode="after")
    def _valid(self) -> FastPassCfg:
        if (self.noise_grow_per is None) != (self.noise_max_contracts is None):
            raise ValueError("fast_pass cfg: noise_grow_per and noise_max_contracts go together")
        if self.noise_max_contracts is not None and self.noise_max_contracts < self.noise_contracts:
            raise ValueError("fast_pass cfg: noise_max_contracts must be >= noise_contracts")
        if (self.candace_grow_per is None) != (self.candace_max_contracts is None):
            raise ValueError("fast_pass cfg: candace_grow_per and candace_max_contracts go together")
        if self.candace_max_contracts is not None and self.candace_max_contracts < self.candace_contracts:
            raise ValueError("fast_pass cfg: candace_max_contracts must be >= candace_contracts")
        if self.late_steps and self.late_contracts is None:
            raise ValueError("fast_pass cfg: late_steps need late_contracts")
        for steps, base in (
            (self.noise_steps, self.noise_contracts),
            (self.candace_steps, self.candace_contracts),
            (self.late_steps, self.late_contracts or 1),
        ):
            if any(x.contracts > base for x in steps):
                raise ValueError("fast_pass cfg: brake contracts must not exceed the normal contracts (tighten-only)")
            ordered = sorted(steps, key=lambda x: x.cushion_usd)
            if any(b.contracts < a.contracts for a, b in pairwise(ordered)):
                raise ValueError("fast_pass cfg: a higher cushion step must not trade fewer contracts than a lower one")
        return self


FastPass150kCfg = FastPassCfg  # D156 name kept


class SizeTierCfg(_M):
    """D63: one row of the automatic size table (account size → micros, drawdown brake)."""

    account_size: D
    mll: D
    contracts: int
    brake_below: D | None = None
    brake_contracts: int | None = None
    grow_per: D | None = None  # D66 (eval tables): +1 micro per grow_per $ of cushion beyond the first
    max_contracts: int | None = None
    day_lock_pct: D | None = None  # D66 (eval tables): stop for the day once today's profit ≥ x × remaining target
    stop_usd: D | None = None  # D70 (eval tables): emergency stop per micro for this row (default: the strategy's stop)
    taper_below_remaining: D | None = None  # D69 (eval tables): fraction of the target still to earn
    taper_contracts: int | None = None  # D69: micros once less than that fraction of the target remains

    @model_validator(mode="after")
    def _valid(self) -> SizeTierCfg:
        if self.stop_usd is not None and self.stop_usd <= 0:
            raise ValueError("size_table: stop_usd > 0")
        if self.grow_per is not None and (
            self.grow_per <= 0 or not self.max_contracts or self.max_contracts < self.contracts
        ):
            raise ValueError("size_table: grow_per > 0 needs max_contracts ≥ contracts")
        if self.day_lock_pct is not None and not (D(0) < self.day_lock_pct <= D(1)):
            raise ValueError("size_table: 0 < day_lock_pct ≤ 1")
        if (self.taper_below_remaining is None) != (self.taper_contracts is None):
            raise ValueError("size_table: taper_below_remaining and taper_contracts go together")
        bad_taper = (
            self.taper_below_remaining is not None
            and self.taper_contracts is not None
            and (not (D(0) < self.taper_below_remaining < D(1)) or not (1 <= self.taper_contracts < self.contracts))
        )
        if bad_taper:
            raise ValueError("size_table: 0 < taper_below_remaining < 1 and 1 ≤ taper_contracts < contracts")
        if self.account_size <= 0 or self.mll <= 0 or self.contracts < 1:
            raise ValueError("size_table: account_size, mll > 0 and contracts ≥ 1")
        if (self.brake_below is None) != (self.brake_contracts is None):
            raise ValueError("size_table: brake_below and brake_contracts go together")
        bad_brake = (
            self.brake_below is not None
            and self.brake_contracts is not None
            and (not (D(0) < self.brake_below < D(1)) or not (1 <= self.brake_contracts < self.contracts))
        )
        if bad_brake:
            raise ValueError("size_table: 0 < brake_below < 1 and 1 ≤ brake_contracts < contracts")
        return self


class StructureFilterCfg(_M):
    """D76: order-block (OB) + SMT (MNQ vs MES) FILTER for NOISE / PM_FADE. Default OFF: nothing blocks;
    with shadow_log the verdict (what it WOULD have blocked, and the OB anchor stop) is stored on the signal.
    A filter can only block.
    Study (docs/results/session12): no variant improved both win rate and profit held-out -> keep enabled=false."""

    enabled: bool = False  # true = a blocked entry becomes a SKIP (OB_BLOCK / SMT_BLOCK)
    shadow_log: bool = True
    ob_filter: bool = True
    ob_tf_min: int = 1
    ob_body_atr: D = D("1.5")
    ob_swing_bars: int = 10
    ob_dist_pts: D = D("25")
    smt_filter: bool = False  # needs MES 1-minute bars in the feed; skipped when absent
    smt_lookback: int = 20
    smt_valid_bars: int = 15
    # D77: Big Beluga MSO divergence gate (G6 style): block an entry when an OPPOSING MSO divergence printed in the last
    # mso_div_minutes. Measured (docs/results/session13): noise-level (5 trades blocked) -> OFF.
    mso_div_filter: bool = False
    mso_tf_min: int = 5
    mso_div_minutes: int = 30
    anchor_buffer_pts: D = D("2")  # shadow only: where an OB-anchored stop would sit (never applied live)


TRAIL_STRATEGIES = ("noise", "pm_fade", "ai_bias", "ai_duo", "order_flow")  # D122: per-strategy toggles


class TrailStepCfg(_M):
    """D122: one k step of the dynamic trail — k × ATR while the open profit is below until_r (None = after)."""

    until_r: D | None = None
    k: D


class DynamicTrailCfg(_M):
    """D122 (user 2026-11-11): intelligent dynamic trailing stop, per-strategy toggles (default OFF, UNVERIFIED — no
    backtest). Ratchet-only broker stop moves (management/dynamic_trail.py): activates after activate_r (stop →
    breakeven + fee cover), then trails max(k × ATR, last closed swing bar) behind the best price, k tightening
    with profit and × low_vol_mult in a low-ATR (compression) regime; never closer than min_distance_ticks to the
    market. The strategy's TP and own exits stay. Order Flow (AR type) also gets its D101 candle trail when ON."""

    noise: bool = False
    pm_fade: bool = False
    ai_bias: bool = False
    ai_duo: bool = False
    order_flow: bool = False
    activate_r: D = Field(default=D("1.0"), ge=D("0.5"), le=D("3"))
    min_distance_ticks: int = Field(default=8, ge=2, le=200)
    atr_tf_min: Literal[1, 5] = 5
    atr_period: int = Field(default=14, ge=5, le=50)
    swing_tf_min: Literal[1, 5] = 5
    steps: list[TrailStepCfg] = [
        TrailStepCfg(until_r=D("2"), k=D("2.0")),
        TrailStepCfg(until_r=D("3"), k=D("1.5")),
        TrailStepCfg(until_r=None, k=D("1.0")),
    ]
    low_vol_percentile: D = Field(default=D("0.25"), ge=D(0), le=D("0.5"))
    low_vol_mult: D = Field(default=D("0.75"), ge=D("0.5"), le=D(1))
    low_vol_lookback: int = Field(default=50, ge=20, le=500)
    k_floor: D = Field(default=D("0.5"), ge=D("0.25"), le=D(2))

    @model_validator(mode="after")
    def _check(self) -> DynamicTrailCfg:
        st = self.steps
        if not st or st[-1].until_r is not None or any(x.until_r is None for x in st[:-1]):
            raise ValueError("dynamic_trail.steps: the last step (only) has until_r null")
        ups = [x.until_r for x in st[:-1]]
        if any(u is None or u <= self.activate_r for u in ups) or ups != sorted(set(ups)):  # type: ignore[type-var]
            raise ValueError("dynamic_trail.steps: until_r strictly increasing and above activate_r")
        ks = [x.k for x in st]
        if any(not (D("0.5") <= k <= D(4)) for k in ks) or ks != sorted(ks, reverse=True):
            raise ValueError("dynamic_trail.steps: k within 0.5–4 and never larger at a higher profit (tightening)")
        if self.k_floor > ks[-1]:
            raise ValueError("dynamic_trail.k_floor ≤ the last step's k")
        return self


class CushionCfg(_M):
    """D122 (user 2026-11-11): cushion level controls, per-strategy toggles (default OFF, UNVERIFIED). cushion =
    equity incl. open P&L − current MLL, as a share of the plan's MLL distance (max loss). Levels only ever TIGHTEN
    (risk/cushion.py): NORMAL ≥ normal_min · REDUCE (−reduce_size_minus micros, min 1; trail k −reduce_k_minus) ·
    MINIMAL (1 micro, trail k −minimal_k_minus, ≤ minimal_max_trades trades/day) · STOP < minimal_min (no new entries
    until the next session). On top of the kill switch, size-table brake, DLL, consistency — never loosens them."""

    noise: bool = False
    pm_fade: bool = False
    ai_bias: bool = False
    ai_duo: bool = False
    order_flow: bool = False
    normal_min: D = Field(default=D("0.75"), ge=D("0.10"), le=D("0.95"))
    reduce_min: D = Field(default=D("0.50"), ge=D("0.10"), le=D("0.95"))
    minimal_min: D = Field(default=D("0.25"), ge=D("0.05"), le=D("0.90"))
    reduce_size_minus: int = Field(default=1, ge=1, le=10)
    reduce_k_minus: D = Field(default=D("0.25"), ge=D(0), le=D(1))
    minimal_k_minus: D = Field(default=D("0.5"), ge=D(0), le=D("1.5"))
    minimal_max_trades: int = Field(default=1, ge=1, le=5)

    @model_validator(mode="after")
    def _check(self) -> CushionCfg:
        if not (self.minimal_min < self.reduce_min < self.normal_min):
            raise ValueError("cushion: minimal_min < reduce_min < normal_min")
        if self.minimal_k_minus < self.reduce_k_minus:
            raise ValueError("cushion: minimal_k_minus ≥ reduce_k_minus (a lower cushion never trails looser)")
        return self


# D105 (LunqFX) + D107 (Opening drive): removed strategies - their keys in old plan files / stored settings are ignored
LEGACY_LUNQFX_KEYS = (
    "lunqfx", "lunqfx_structure", "open_drive", "open_drive_cfg",
    "noise_ai_split", "noise_ai_split_share",  # D174: the D92 NOISE + AI Duo split button was removed; old saves ignore it
)  # fmt: skip
REMOVED_PRESETS = (
    "pro25k_classic",
)  # D174: the superseded NOISE preset was removed; a save naming it loads as "custom"


def capped_eval_table(table: list[SizeTierCfg], caps: list[EvalCapCfg]) -> list[SizeTierCfg]:
    """D133 / I1: lower each row to its cap (base size, growth ceiling, brake); a row whose growth ceiling is no
    longer above its base size stops growing. Only ever lowers a size."""
    by = {c.account_size: c.max_contracts for c in caps}
    out = []
    for t in table:
        cap = by.get(t.account_size)
        if cap is None or (t.contracts <= cap and (t.max_contracts or 0) <= cap):
            out.append(t)
            continue
        n = min(t.contracts, cap)
        mx = None if t.max_contracts is None else min(t.max_contracts, cap)
        grow = t.grow_per if mx is not None and mx > n else None
        upd: dict[str, Any] = {"contracts": n, "grow_per": grow, "max_contracts": mx if grow is not None else None}
        if t.brake_contracts is not None:
            upd["brake_contracts"] = min(t.brake_contracts, n)
        if t.taper_contracts is not None and t.taper_contracts >= n:
            upd["taper_below_remaining"], upd["taper_contracts"] = None, None
        out.append(t.model_copy(update=upd))
    return out


# D151: strategies the TradingAgents advisor runs in front of (their TradePlanRow modes)
ADVISED_MODES = (
    "JJ_FPT",
    "GALA_PA",
    "CONTI_ORB",
    "CONTI_VWAP",
    "OKALA_8020",
    "BRUNI_STRUCTURE",
    "CANDACE_ICT",
)


class AdvisorCfg(_M):
    """D151 / D176: TradingAgents is an ADVISOR ONLY for every strategy and NEVER a gate: OFF | ADVISORY (default).
    It can not block, skip, shrink, delay or reverse a trade. An old saved GATE loads as ADVISORY."""

    mode: Literal["OFF", "ADVISORY"] = "ADVISORY"
    skip_strategies: list[str] = []
    # D160: TradingAgents bias runs this many minutes before each session start (earliest entry window, ET), shown on
    # the Order Flow card when AR side-by-side is on. Advisory; the ledger rules above are unchanged.
    pre_session_runs_min: list[int] = [240, 60, 30]

    @model_validator(mode="before")
    @classmethod
    def _upper(cls, v: Any) -> Any:
        if isinstance(v, dict) and isinstance(v.get("mode"), str):
            m = v["mode"].strip().upper()
            v = {**v, "mode": "ADVISORY" if m == "GATE" else m}  # D176: GATE no longer exists
        if isinstance(v, dict) and isinstance(v.get("skip_strategies"), list):  # D247: a stored removed name is dropped
            v = {**v, "skip_strategies": [x for x in v["skip_strategies"] if x != "ORDER_FLOW_AUCTION"]}
        return v

    @model_validator(mode="after")
    def _known(self) -> AdvisorCfg:
        runs = self.pre_session_runs_min
        if len(set(runs)) != len(runs) or any(not 5 <= m <= 600 for m in runs):
            raise ValueError("advisor.pre_session_runs_min: unique minutes within 5-600")
        bad = [x for x in self.skip_strategies if x not in ADVISED_MODES]
        if bad:
            raise ValueError(f"advisor.skip_strategies: unknown {bad} (allowed {list(ADVISED_MODES)})")
        return self


class StrategyCfg(_M):
    """D55: which strategies may trade (buttons on the Strategy page). D105: the LunqFX button/keys were removed;
    old plan files / stored settings that still carry them are tolerated and ignored (see _apply_preset)."""

    # D82: Strategy preset (config/strategy_presets.yaml) — overlays noise_cfg stop/profit lock, noise, pm_fade and the
    # size tables before validation. None = "custom" (the plan file's own values).
    preset: str | None = None
    noise: bool = False
    ai_bias: Literal[False] = False  # D252: retired "AI only" button; can never be on
    pm_fade: bool = False
    ai_duo: bool = False  # D252: "TradingAgents" second main strategy (key kept; default OFF)
    order_flow: bool = False  # D95: Order Flow button (UNVERIFIED, default OFF; D102: not forced paper-only)
    jj_fpt: bool = False  # JJ F.P.T STRAT button (user 2026-11-14; docs/JJ_FPT_RULES.md), default OFF
    mgc_noise_candace: bool = False  # D165 "NOISE + CANDACE · MGC" button (30-day yfinance test only), default OFF
    candace_ict: bool = False  # D149 CANDACE ICT SCALP button (docs/CANDACE_ICT_RULES.md), default OFF
    bruni_structure: bool = False  # D148 BRUNI STRUCTURE button (docs/BRUNI_RULES.md), default OFF
    okala_8020: bool = False  # D145 OKALA 8020 button (docs/OKALA_8020_RULES.md), default OFF
    conti_vwap: bool = False  # D147 CONTI VWAP button (docs/CONTI_RULES.md C), default OFF
    conti_orb: bool = False  # D146 CONTI ORB button (docs/CONTI_RULES.md B), default OFF
    gala_pa: bool = False  # D144 GALA PRICE ACTION button (docs/GALA_RULES.md), default OFF
    # D115 (user 2026-11-11): the plan's per-trade worst-case cap for EVERY fixed-size strategy (qty × (stop ticks ×
    # tick value + fee + slippage)); the size is reduced to fit, 0 contracts → STOP_TOO_WIDE. None = off.
    max_trade_risk_usd: D | None = Field(default=None, gt=D(0))
    # D57: NOISE / AI_BIAS scale their emergency stop down as the account draws down instead of pausing at the pause
    # floor: worst case ≤ this fraction of the room (DLL left / distance to MLL − kill distance); None = old pause.
    drawdown_shrink: D | None = D("0.6")
    drawdown_min_stop_pct: D = D("0.002")  # a stop tighter than 0.2% of price is noise → skip DRAWDOWN_TOO_DEEP
    noise_cfg: NoiseCfg = NoiseCfg()
    ai_bias_cfg: AiBiasCfg = AiBiasCfg()
    pm_fade_cfg: PmFadeCfg = PmFadeCfg()
    ai_duo_cfg: AiDuoCfg = AiDuoCfg()
    order_flow_cfg: OrderFlowCfg = OrderFlowCfg()
    jj_fpt_cfg: JjFptCfg = JjFptCfg()
    gala_pa_cfg: GalaPaCfg = GalaPaCfg()
    conti_orb_cfg: ContiOrbCfg = ContiOrbCfg()
    conti_vwap_cfg: ContiVwapCfg = ContiVwapCfg()
    okala_8020_cfg: Okala8020Cfg = Okala8020Cfg()
    bruni_structure_cfg: BruniStructureCfg = BruniStructureCfg()
    candace_ict_cfg: CandaceIctCfg = CandaceIctCfg()
    mgc_noise_candace_cfg: MgcNoiseCandaceCfg = MgcNoiseCandaceCfg()  # D165
    advisor: AdvisorCfg = AdvisorCfg()  # D151
    ta_mgc_cfg: TaMgcCfg = TaMgcCfg()
    dynamic_trail: DynamicTrailCfg = DynamicTrailCfg()  # D122
    cushion: CushionCfg = CushionCfg()  # D122
    structure_filters: StructureFilterCfg = StructureFilterCfg()
    # D63: automatic size for NOISE / PM_FADE by each account's own size (empty = noise_cfg / pm_fade_cfg.contracts)
    size_table: list[SizeTierCfg] = []
    # D74 (user 2026-11-10): AI-bias SIZING (study docs/results/session11/ai_bias_sizing_study.md, version B): when the
    # daily AI call agrees with the trade side +1 micro (never above the tier's base size + 1), disagrees −1 (min 1).
    # Only accounts of size ≥ ai_sizing_min_account (100K/150K) and only once the live ledger is proven:
    # ≥ min_calls scored calls with observed hit rate ≥ ai_sizing_min_accuracy. Never blocks.
    # DLL / D57 / worst-case checks still apply.
    ai_sizing: bool = True
    # D77: accuracy the AI record must PROVE (Wilson lower bound) before the AI call may BLOCK a NOISE entry.
    # Shipped default
    # 0.70 (D55); the user may choose 0.60/0.65 after reading docs/results/session13/README.md. Allowed 0.55-0.95.
    ai_gate_min_accuracy: D = Field(default=D("0.70"), ge=D("0.55"), le=D("0.95"))
    ai_sizing_min_account: D = D("100000")
    ai_sizing_min_accuracy: D = D("0.60")
    ai_sizing_min_calls: int = 60
    # D64: Strategy-page button "High risk" switches NOISE / PM_FADE sizing to size_table_high (same brake system)
    high_risk: bool = False
    size_table_high: list[SizeTierCfg] = []
    # D127 (user 2026-11-12): Strategy-page toggle "NOISE size: Suggested / As configured". Suggested = the lowest-bust
    # sizes of the session-19 study (docs/results/session19/refine/RESULTS.md §4): 25K 1 · 50K 1 · 100K 2 · 150K 3.
    # Off (default) = the configured table (size_table or size_table_high). Only NOISE / PM_FADE size; all checks stay.
    suggested_size: bool = False
    size_table_suggested: list[SizeTierCfg] = []
    # D132 (user 2026-11-12): Strategy-page toggle — NOISE profit-lock trigger 100 pt (off, default = session-19
    # preset C) or noise_cfg.profit_lock_trigger_alt_pts (80 pt, experimental). Lock distance unchanged.
    noise_lock_alt: bool = False
    # D137 (user 2026-11-13: "All my drawdown will be EOD"): Strategy-page toggle. On = for EOD-drawdown accounts the
    # kill switch / MLL-breach watchdog looks at the CLOSED balance only (open losses do not stop the account); the
    # $250 broker stop, DLL flatten and the pre-trade room check still apply. Default OFF = balance + open P&L.
    # Confirmed (user 2026-11-13): on EOD accounts an open loss touching the floor does not breach by itself.
    eod_closed_balance: bool = False
    # D156 (user 2026-11-22): Strategy-page toggle "150K fast pass" (default OFF): EVAL-stage accounts of the plan's
    # fast_pass_150k_cfg.account_size only — NOISE 4 micros @ $100 stop, CANDACE 3, cushion brake (risk/fast_pass.py).
    # A plan file without fast_pass_150k_cfg → inert. Every Lucid / Paytience check still runs after (shrink/skip only).
    fast_pass_150k: bool = False
    fast_pass_150k_cfg: FastPassCfg | None = None
    # D157 (user 2026-11-22): same switch for the 25K (NOISE 1 @ $75 + CANDACE 2, brake 1) and 100K plans; each applies
    # only when the account's own size equals that plan's cfg.account_size. Default OFF; inert without the cfg.
    fast_pass_25k: bool = False
    fast_pass_25k_cfg: FastPassCfg | None = None
    fast_pass_100k: bool = False
    fast_pass_100k_cfg: FastPassCfg | None = None
    fast_pass_50k: bool = False  # D162
    fast_pass_50k_cfg: FastPassCfg | None = None
    # D166: option INSIDE the fast-pass cards (default OFF, UNVERIFIED): late-day momentum as a 3rd edge. Active only
    # while that plan's fast pass is ON, EVAL stage and own size; sizes in fast_pass_*_cfg.late_contracts/late_steps.
    fast_pass_late_day: bool = False
    # D180 (user 2026-11-24): optional 150K-only funded / live day stop at this % of the eval target (UNVERIFIED, funded
    # study 30-33 %), default OFF. The two stage switches themselves are risk profiles (typed phrase), not plan keys.
    fast_pass_funded_day_stop: bool = False
    fast_pass_funded_day_stop_pct: D = D(30)
    late_day_cfg: LateDayCfg = LateDayCfg()
    # D133 / I1 (user 2026-11-12): Evaluation-Mode size toggle. On (default) = each eval-table row is capped at
    # eval_size_caps (session 19, Mondays off, 7.5 yr: 150K×3 pass/bust 83/15 vs ×4 75/24; 100K×2 83/15 vs ×3 69/31,
    # ×4 58/42 → no grow above 2). Off = the eval tables as written (150K 4 micros, 100K grows to 4).
    eval_size_s19: bool = True
    eval_size_caps: list[EvalCapCfg] = []

    # D66: Evaluation Mode (EVAL stage only, non-negotiable 10) sizes NOISE / PM_FADE from this table when present
    size_table_eval: list[SizeTierCfg] = []
    size_table_eval_high: list[SizeTierCfg] = []  # D69: Evaluation Mode when the High-risk button is on

    @model_validator(mode="before")
    @classmethod
    def _apply_preset(cls, data: Any) -> Any:
        if isinstance(data, dict) and any(k in data for k in LEGACY_LUNQFX_KEYS):
            data = {
                k: v for k, v in data.items() if k not in LEGACY_LUNQFX_KEYS
            }  # D105/D107: removed strategies, ignored
        if isinstance(data, dict) and data.get("preset") in REMOVED_PRESETS:
            data = {**data, "preset": None}
        if not isinstance(data, dict) or not data.get("preset"):
            return data
        presets = load_presets()
        key = str(data["preset"])
        if key not in presets:
            raise ValueError(f"unknown strategy preset {key!r} (known: {', '.join(sorted(presets))})")
        out = dict(data)
        for k, v in presets[key]["overlay"].items():
            out[k] = {**(out.get(k) or {}), **v} if isinstance(v, dict) else v
        return out

    def active_eval_table(self) -> list[SizeTierCfg]:
        table = self.size_table_eval_high if self.high_risk and self.size_table_eval_high else self.size_table_eval
        return capped_eval_table(table, self.eval_size_caps) if self.eval_size_s19 else table

    def noise_profit_lock(self) -> tuple[D, D] | None:
        """D82 lock (trigger pts, lock pts) or None; D132 toggle swaps in the alternative trigger when configured."""
        nc = self.noise_cfg
        if nc.profit_lock_trigger_pts is None or nc.profit_lock_pts is None:
            return None
        alt = nc.profit_lock_trigger_alt_pts
        return (alt if self.noise_lock_alt and alt is not None else nc.profit_lock_trigger_pts), nc.profit_lock_pts

    def active_size_table(self) -> list[SizeTierCfg]:
        if self.suggested_size and self.size_table_suggested:
            return self.size_table_suggested
        return self.size_table_high if self.high_risk and self.size_table_high else self.size_table


class ScoreCfg(_M):
    weights: dict[str, D]
    min_score: D
    neutral_min_score: D
    exclude_unknown: bool = False  # D35: unknown items (neutral bias, unproven T2 rate) leave the maximum
    osc_strength_min: D
    tp_rate_min: D
    tp_rate_min_samples: int
    div_lookback_bars: int
    session_open_c1_weight: D
    session_open_times: list[str]
    smt_weight: D


class EntryCfg(_M):
    mode: Literal["market", "limit_cisd"]
    limit_timeout_bars: int
    max_wait_bars: int


class ProfileTF(_M):
    ltf: str
    htf: str


class Profiles(_M):
    TIGHT: ProfileTF
    STD: ProfileTF
    std_min_risk_base: D
    # D35: which profiles may trade. ["STD"] = intraday 5m→1H only (user: intraday over scalping).
    enabled: list[Literal["TIGHT", "STD"]] = Field(default_factory=lambda: ["TIGHT", "STD"], min_length=1)  # type: ignore[arg-type]


class GuardCfg(_M):
    mode: Literal["auto", "on", "off"]
    partial_fraction_of_tp: D
    partial_qty: Literal["ceil_half"]
    runner_trail_r: D
    min_contracts_on: int
    min_contracts_off: int
    early_exits_until_r: D


class InternalCfg(_M):
    risk_pct_by_score: dict[int, D]
    risk_pct_floor: D
    risk_pct_middle: D
    risk_pct_ceiling: D
    risk_pct_absolute_bounds: tuple[D, D]
    max_risk_usd: D | None
    warmup_trades: int
    day_lockin_r: D
    dd_floor_pct: D
    streak_floor_losses: int
    streak_release_wins: int
    pause_below_risk_base: D
    dll_safety_margin: D
    max_trades_per_day: int
    low_risk_max_trades_per_day: int = 7  # D36: Lower-risk mode doubles max trades, capped here
    max_consecutive_losses_per_day: int
    internal_max_micros: int
    kill_switch_mll_distance: D
    adverse_half_enabled: bool = True  # user rule: half off near the stop when every confirmation is against
    adverse_half_at: D = Field(default=D("0.90"), ge=D("0.85"), le=D("0.95"))
    cushion_target_balance: D
    cap_guard_total_above_buffer: D
    consistency_day_stop_buffer_pct: D
    consistency_on_funded: bool
    funded_consistency_pct: D
    funded_consistency_reference_min: D
    auto_flatten: str
    hard_flat: str
    windows: list[tuple[str, str]]
    no_entry_before_news_min: int
    news_flatten_before_min: int


class GateCfg(_M):
    min_trades: int
    min_e_net_r: D
    min_pf: D
    max_violations: int


class OneToOneFilters(_M):
    target_within_t1: bool
    t1_rate_min: D
    t1_rate_min_samples: int
    min_score: D
    require_choch: bool
    require_bias_and_htf: bool
    atr_pct_band: tuple[D, D]
    atr_pct_min_samples: int
    news_after_min: int


class ScalpMode(_M):
    """User button: quick trades on the same confluence + 1:1 win-rate filters, smaller target, time limit."""

    enabled: bool = False
    target_r: D = Field(default=D("0.5"), ge=D("0.3"), le=D("1.0"))
    max_hold_s: int = Field(default=60, ge=25, le=300)
    runner_r: D = Field(default=D("2.0"), ge=D("1.0"), le=D("3.0"))  # where the second half aims (never past 3R)
    trail_r: D = Field(default=D("0.5"), ge=D("0.25"), le=D("1.0"))  # runner trails this far behind the best price


class OneToOneMode(_M):
    enabled: bool
    rr: D
    partial_at_fraction_of_tp: D
    partial_qty_fraction: D
    max_consecutive_losses_per_day: int
    max_trades_per_day: int
    extended_max_trades_per_day: int
    extend_after_win_streak: int
    breakeven_after_partial: bool
    single_contract_lock_r: D
    single_contract_lock_bounds: tuple[D, D]
    stages: list[Literal["EVAL", "FUNDED", "LIVE"]]
    gate: GateCfg
    filters: OneToOneFilters


class TargetSessions(_M):
    target: int
    max: int


class EvalModeCfg(_M):
    default_on: bool
    applies_to_stages: list[Literal["EVAL"]]
    confirm_phrase: str
    risk_pct_by_score: dict[int, D]
    risk_pct_floor: D
    risk_pct_middle: D
    risk_pct_ceiling: D
    max_risk_usd: D
    warmup_trades: int
    target_sessions: TargetSessions
    auto_off_on_stage_change: bool
    pace_escalation: Literal[False]  # never raise risk to catch up (§11C)
    one_to_one: bool = False  # D23: 1:1 plans on EVAL accounts while Evaluation Mode is on


class FastLadderStep(_M):
    cushion_frac: D  # step applies while cushion (risk_base) >= cushion_frac x the loss limit (MLL)
    extra: int  # micros added on top of the base size while it applies


class FastLadderCfg(_M):
    enabled: bool = False
    steps: list[FastLadderStep] = []
    max_contracts: int = 1  # hard ceiling for base + ladder + early extras


class FastHarvestCfg(_M):
    enabled: bool = False
    day_stop_pct_of_target: D = D(
        "35"
    )  # stop new entries once today's profit >= x% of the profit target (tighten only)


class FastEarlyCfg(_M):
    enabled: bool = False
    first_trades: int = 0  # applies only to the first N closed trades of the stage ...
    until_profit_frac: D | None = None  # ... and/or only while the eval profit is below this share of the target
    cushion_frac: D = D("0.5")  # ... and only while cushion >= cushion_frac x the loss limit
    risk_pct: D | None = None  # score-tier path: raise the risk % to this (never lowers it)
    extra_contracts: int = 0  # fixed-size path: micros added


class FastQualityCfg(_M):
    enabled: bool = False
    mode: Literal["prev_day", "trailing"] = "prev_day"  # skip a day after a losing day / a losing trailing window
    trailing_days: int = 10


class FastEvalCfg(_M):
    """D87 Fast Evaluation (EVAL stage ONLY, non-negotiable 10; PAPER like everything else). Four independent
    mechanisms, each with its own switch. Never touches kill switch, DLL/MLL, gates, R:R, hedge/news/flat rules."""

    default_on: bool = False
    applies_to_stages: list[Literal["EVAL"]] = ["EVAL"]
    confirm_phrase: str = "ENABLE FAST EVALUATION"
    ladder: FastLadderCfg = FastLadderCfg()
    harvest: FastHarvestCfg = FastHarvestCfg()
    early: FastEarlyCfg = FastEarlyCfg()
    quality_day: FastQualityCfg = FastQualityCfg()
    pace_escalation: Literal[False] = False  # no martingale, no catching up

    @model_validator(mode="after")
    def _valid(self) -> FastEvalCfg:
        if any(st.extra < 1 or st.cushion_frac <= 0 for st in self.ladder.steps):
            raise ValueError("fast_eval.ladder: every step needs extra >= 1 and cushion_frac > 0")
        fr = [st.cushion_frac for st in self.ladder.steps]
        if fr != sorted(fr) or len(set(fr)) != len(fr):
            raise ValueError("fast_eval.ladder: steps must have strictly ascending cushion_frac")
        ex = [st.extra for st in self.ladder.steps]
        if ex != sorted(ex):
            raise ValueError("fast_eval.ladder: extra must not decrease as the cushion grows")
        if self.ladder.max_contracts < 1:
            raise ValueError("fast_eval.ladder.max_contracts >= 1")
        h = self.harvest.day_stop_pct_of_target
        if not (D(0) < h <= D(100)):
            raise ValueError("fast_eval.harvest.day_stop_pct_of_target must be in (0, 100]")
        e = self.early
        if e.first_trades < 0 or e.extra_contracts < 0 or not (D(0) < e.cushion_frac <= D(1)):
            raise ValueError("fast_eval.early: first_trades >= 0, extra_contracts >= 0, 0 < cushion_frac <= 1")
        if e.until_profit_frac is not None and not (D(0) < e.until_profit_frac <= D(1)):
            raise ValueError("fast_eval.early.until_profit_frac must be in (0, 1]")
        if e.enabled and e.first_trades == 0 and e.until_profit_frac is None:
            raise ValueError("fast_eval.early: enabled needs first_trades > 0 or until_profit_frac")
        if e.risk_pct is not None and not (D(0) < e.risk_pct <= D("0.14")):
            raise ValueError("fast_eval.early.risk_pct must be in (0, 0.14] (the Evaluation Mode ceiling)")
        if self.quality_day.trailing_days < 1:
            raise ValueError("fast_eval.quality_day.trailing_days >= 1")
        return self


class BiasCfg(_M):
    provider: str
    pinned_version: str  # D234: the reference line (major.minor) the installed TradingAgents must be on
    pinned_commit: str
    repo_url: str
    track_branch: str = "0.7.x"  # D234: branch whose tip is installed at every launch (Python line, never v1.x)
    proxy: dict[str, str]
    timeout_min: int
    rating_map: dict[str, Literal["LONG_ONLY", "SHORT_ONLY", "NEUTRAL"]]
    unknown: Literal["NO_TRADE"]
    backtest_source: Literal["recorded_only"]


class SmtCfg(_M):
    enabled: bool
    pair: list[str]


class MsoCfg(_M):
    """D91: BigBeluga MSO. OFF by default: gates G4-G6 and the MSO score components are not evaluated, and LunqFX
    (which needs them) can only run in SHADOW. The parameters stay for the opt-in path and the old regression tests."""

    enabled: bool = False  # D120: dormant (MSO removed from UI, pine, webhook)
    pivot_left: int = Field(ge=1, le=50)
    pivot_right: int = Field(ge=1, le=50)
    mom_length: int = Field(ge=1, le=200)
    smooth_length: int = Field(ge=1, le=200)
    div_pivot_left: int = Field(ge=1, le=50)
    div_pivot_right: int = Field(ge=1, le=50)


class IndicatorsCfg(_M):
    require_c2_close_inside_c1: Literal[True]  # pillar
    mso: MsoCfg


class WebhookCfg(_M):
    heartbeat_max_age_s: int = Field(ge=1, le=300)
    event_max_age_s: int = Field(ge=1, le=600)
    max_future_skew_s: int = Field(ge=0, le=60)
    rate_limit_per_min: int = Field(ge=10)
    max_body_bytes: int = Field(ge=1024, le=1_048_576)
    stale_after_bar_multiple: int = Field(ge=1, le=10)
    realtime_max_lag_s: int = Field(default=90, ge=5, le=900)  # D112: 1m bar close → app receipt above this = DELAYED


class MonitorCfg(_M):
    """D235: connection-speed card. A metric whose p95 (ms) exceeds this shows a gold 'slow' badge. Display only."""

    latency_warn_ms: int = Field(default=1000, ge=10, le=60_000)


class ReliabilityCfg(_M):
    """Restart / lost-signal / feed-loss protection (session 14). Thresholds are rules config, never hardcoded."""

    feed_guard_enabled: bool = True  # position open + no 1-minute bar: warn, then flatten (FEED_LOST)
    feed_warn_min: int = Field(default=3, ge=1, le=30)  # no bar for this long → error alert + new entries blocked
    feed_flatten_min: int = Field(default=6, ge=2, le=60)  # no bar for this long → flatten (protective, no hold)
    reprocess_window_min: int = Field(default=5, ge=1, le=30)  # unprocessed heartbeats this recent are replayed
    missed_check_alert_s: int = Field(default=90, ge=30, le=600)  # NOISE check minute without a stored bar
    # B5 (session 20): household hedge lock also counts our own trades opened this recently and not closed yet (the
    # broker position may lag), on top of every trade the order manager still tracks. Tighten-only.
    hedge_inflight_s: int = Field(default=120, ge=10, le=900)

    @model_validator(mode="after")
    def _order(self) -> ReliabilityCfg:
        if self.feed_flatten_min <= self.feed_warn_min:
            raise ValueError("reliability: feed_flatten_min must be greater than feed_warn_min")
        return self


class ScheduleCfg(_M):
    reconcile_reset: str
    eod_update: str = "16:50"
    calendar: str
    bias: str
    preflight: str
    sync: list[str]
    sync_every_min: int
    report: str
    payouts: str
    nightly_backtest: str
    lab_cycle: str


class AutoResume(_M):
    paper: bool
    live: bool


class AutomationCfg(_M):
    default_mode: Literal["OFF", "SEMI", "FULL"]
    accounts_to_trade: int = Field(ge=1, le=10)  # household = up to 5 funded + 5 live (config/household.yaml)
    selection_mode: Literal["priority", "manual"]
    semi_auto_sessions_per_stage: int
    auto_arm_new_accounts: bool
    require_external_attestation: bool
    auto_resume_after_recovery: AutoResume


class PayoutsCfg(_M):
    frequency: Literal["weekly", "on_demand", "every_n_sessions"]
    check_time: str
    sweep_above: D
    skim_mode: Literal["half", "off"]
    block_trading_while_pending: bool
    # D65 (user 2026-11-09, Lucid Pro: no payout window, request any day once eligible): "max_eligible" plans the
    # largest allowed payout (balance − buffer, capped) when the cycle profit ≥ min_cycle_profit and the largest day ≤
    # the funded consistency %; "every_n_sessions" checks once per session at session_check_time, at least
    # min_sessions_between sessions after the last payout. min_pct_of_cap: wait until the payout is ≥ this × the cap
    # (study: 0.5 = most take-home on 100K / 150K Regular); null = request as soon as eligible.
    mode: Literal["sweep_skim", "max_eligible"] = "sweep_skim"
    min_sessions_between: int = Field(2, ge=1, le=20)
    session_check_time: str = "17:05"
    min_pct_of_cap: D | None = Field(None, gt=0, le=1)


class PurchaseGate(_M):
    min_trades: int
    min_e_net_r: D
    min_pf: D
    max_violations: int
    demo_days: int
    semi_auto_sessions: int


class PlanCfg(_M):
    annual_target_net: D
    annual_floor_net: D
    tools_annual: D
    eval_cost_per_account: D
    trades_per_year_assumed: int
    r_avg_assumed: D


class SelfImprovement(_M):
    enabled: bool
    auto_promote_paper: bool
    cooldown_days: int
    min_oos_trades: int
    min_improvement_r: D
    max_param_step_pct: D
    shadow_min_sessions: int = 10  # §17.3: challenger runs in SHADOW ≥10 sessions / 20 trades before you can approve
    shadow_min_trades: int = 20
    shadow_max_sessions: int = 30  # still short of trades after this → shadow fails (no endless waiting)
    rollback_window_trades: int = 30  # §17.4: live rolling-30 E below the champion's OOS bound → auto-rollback


class RulesConfig(_M):
    account_size: D
    purchase: Purchase
    max_contracts: MaxContracts
    eval: EvalRules
    funded: FundedRules
    live: LiveRules
    session: SessionRules
    behavior: Behavior
    instruments: dict[str, Instrument]
    correlation_groups: dict[str, list[str]]
    super_groups: dict[str, list[str]]
    trade_plan: TradePlanCfg
    filters: Filters
    strategy: StrategyCfg = StrategyCfg()
    score: ScoreCfg
    entry: EntryCfg
    profiles: Profiles
    drawdown_guard: GuardCfg
    internal: InternalCfg
    one_to_one_mode: OneToOneMode
    scalp_mode: ScalpMode = ScalpMode()
    eval_mode: EvalModeCfg
    fast_eval: FastEvalCfg = FastEvalCfg()
    bias: BiasCfg
    smt: SmtCfg
    indicators: IndicatorsCfg
    webhook: WebhookCfg
    reliability: ReliabilityCfg = ReliabilityCfg()
    monitor: MonitorCfg = MonitorCfg()
    schedule: ScheduleCfg
    automation: AutomationCfg
    payouts: PayoutsCfg
    purchase_gate: PurchaseGate
    plan: PlanCfg
    self_improvement: SelfImprovement

    @model_validator(mode="after")
    def _structural(self) -> RulesConfig:
        # Structural sanity only. Full user-setting validation lives in risk/validation.py (§11).
        tp = self.trade_plan
        # D48/D49 (user, binding): every trade aims at least 1.5R (user 2026-11-06: "1.5-2.5"). D36 had quietly
        # lowered the minimum to 1.0 (84% of its trades then aimed below 1.75R) — a plan below 1.5R never loads.
        if not (D("1.5") <= tp.rr_min <= tp.rr_max):
            raise ValueError("trade_plan: need 1.5 <= rr_min <= rr_max (user rule: R:R 1.5-2.5)")
        for name, c in (("internal", self.internal), ("eval_mode", self.eval_mode)):
            if not (c.risk_pct_floor <= c.risk_pct_middle <= c.risk_pct_ceiling):
                raise ValueError(f"{name}: floor <= middle <= ceiling required")
        lo, hi = self.internal.risk_pct_absolute_bounds
        for v in (self.eval_mode.risk_pct_ceiling, self.internal.risk_pct_ceiling):
            if not (lo <= v <= hi):
                raise ValueError("risk % outside absolute bounds")
        for sym, inst in self.instruments.items():
            if inst.super_group not in self.super_groups:
                raise ValueError(f"instrument {sym}: unknown super_group {inst.super_group}")
            if inst.group not in self.correlation_groups or sym not in self.correlation_groups[inst.group]:
                raise ValueError(f"instrument {sym}: not a member of correlation group {inst.group}")
        st, firm = self.strategy, self.max_contracts.micros
        sizes = {  # D115: every strategy's own size stays inside the firm's micro cap for this plan
            "noise_cfg.contracts": st.noise_cfg.contracts,
            "pm_fade_cfg.contracts": st.pm_fade_cfg.contracts,
            "ai_bias_cfg.contracts": st.ai_bias_cfg.contracts,
            "ai_duo_cfg.contracts": st.ai_duo_cfg.contracts,
            "ai_duo_cfg.max_qty": st.ai_duo_cfg.max_qty,
            "order_flow_cfg.contracts": st.order_flow_cfg.contracts,
            "order_flow_cfg.a_plus.contracts": st.order_flow_cfg.a_plus.contracts,
            "order_flow_cfg.fast.contracts": st.order_flow_cfg.fast.contracts if st.order_flow_cfg.fast else 0,
            "order_flow_cfg.medium.contracts": st.order_flow_cfg.medium.contracts if st.order_flow_cfg.medium else 0,
        }
        for table in (st.size_table, st.size_table_high, st.size_table_eval, st.size_table_eval_high):
            for t in table:
                if t.account_size == self.account_size:
                    sizes[f"size_table {t.account_size}"] = max(t.contracts, t.max_contracts or 0)
        over = [k for k, n in sizes.items() if n > firm]
        if over:
            raise ValueError(f"strategy: contracts above the firm max of {firm} micros: {over}")
        mll_min = min(self.eval.max_loss_limit, self.funded.max_loss_limit)
        if st.max_trade_risk_usd is not None and st.max_trade_risk_usd >= mll_min:
            raise ValueError("strategy.max_trade_risk_usd must be below the plan's max loss limit")
        missing = [x for x in self.strategy.order_flow_cfg.instruments if x not in self.instruments]
        if missing:  # D96: tick size / value / fees always come from the instrument config, never from code
            raise ValueError(f"strategy.order_flow_cfg.instruments: no instrument config for {missing}")
        o = self.one_to_one_mode
        if o.rr != D(1):
            raise ValueError("one_to_one_mode.rr must be exactly 1")
        if not (D(0) < o.partial_at_fraction_of_tp < D(1) and D(0) < o.partial_qty_fraction < D(1)):
            raise ValueError("one_to_one_mode partial fractions must be between 0 and 1")
        if not (1 <= o.max_trades_per_day <= o.extended_max_trades_per_day <= 7):  # D36: scalp/1:1 up to 7/day
            raise ValueError("one_to_one_mode: max trades <= extended max trades <= 7")
        if not (self.internal.max_consecutive_losses_per_day <= o.max_consecutive_losses_per_day <= 3):
            raise ValueError("one_to_one_mode allows at most 3 consecutive losses per day")
        if o.extend_after_win_streak < 1:
            raise ValueError("extend_after_win_streak must be >= 1")
        lo, hi = o.single_contract_lock_bounds
        if not (D(0) < lo <= o.single_contract_lock_r <= hi < o.partial_at_fraction_of_tp * o.rr):
            raise ValueError("single_contract_lock_r must sit inside its bounds and below the 75% trigger")
        if o.gate.min_e_net_r < self.purchase_gate.min_e_net_r or o.gate.min_trades < self.purchase_gate.min_trades:
            raise ValueError("1:1 gate can't be looser than the purchase gate")
        f = o.filters
        if f.min_score < self.score.min_score:
            raise ValueError("1:1 filters can only be stricter: min_score below the normal minimum")
        if not (D(0) < f.t1_rate_min < D(1)) or not (D(0) <= f.atr_pct_band[0] < f.atr_pct_band[1] <= D(100)):
            raise ValueError("1:1 filters: t1_rate_min in (0,1) and 0 <= ATR band low < high <= 100")
        if f.news_after_min < self.eval.news_breach_min_after:
            raise ValueError("1:1 news buffer can't be shorter than the firm's")
        if not (D(0) < self.internal.funded_consistency_pct <= D(100)):
            raise ValueError("funded_consistency_pct must be in (0, 100]")
        b = self.behavior
        if b.min_hold_seconds <= b.firm_microscalp_hold_seconds:
            raise ValueError("min_hold_seconds must exceed firm_microscalp_hold_seconds")
        if not (D(0) < b.rapid_trade_warn_pct < b.firm_microscalp_pct):
            raise ValueError("rapid_trade_warn_pct must be below firm_microscalp_pct")
        if self.drawdown_guard.runner_trail_r > D(2):
            raise ValueError("runner_trail_r must be <= 2.0R")
        return self

    def instrument(self, symbol: str) -> Instrument:
        try:
            return self.instruments[symbol]
        except KeyError as e:
            raise KeyError(f"unknown instrument {symbol}") from e

    def super_group_of(self, symbol: str) -> str:
        """Super-group for hedge lock; accepts minis too (NQ, ES...) via correlation groups."""
        for group, members in self.correlation_groups.items():
            if symbol in members:
                for sg, groups in self.super_groups.items():
                    if group in groups:
                        return sg
        raise KeyError(f"no super-group for {symbol}")


class LoadedRules(BaseModel):
    model_config = ConfigDict(frozen=True)
    rules: RulesConfig
    verify_paths: list[str]
    source_text: str


def load_rules(path: Path) -> LoadedRules:
    text = path.read_text(encoding="utf-8")
    return LoadedRules(
        rules=RulesConfig.model_validate(load_yaml_decimal(text)),
        verify_paths=find_verify_paths(text),
        source_text=text,
    )
