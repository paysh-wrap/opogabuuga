"""Effective rules = YAML (firm + defaults) ⊕ latest Firm Rules version ⊕ latest My Settings version (§11).

Every save is validated (structural + §11 validation), versioned (author, time, diff, note), audited, applies to
the next NEW trade, and can be rolled back in one click. Pillars and firm rules are NOT editable via My Settings.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.clock import Clock
from app.config import LoadedRules, RulesConfig, load_yaml_decimal
from app.models import RiskProfile, RuleProfile
from app.risk.risk_base import money
from app.risk.validation import Validation, dll_two_loss_test, max_base_for_stage, validate

# §11B "My Settings" — the only keys editable from the Risk page.
MY_SETTINGS_KEYS: frozenset[str] = frozenset(
    {
        *(
            f"internal.{k}"
            for k in (
                "risk_pct_by_score",
                "risk_pct_floor",
                "risk_pct_middle",
                "risk_pct_ceiling",
                "warmup_trades",
                "day_lockin_r",
                "dd_floor_pct",
                "streak_floor_losses",
                "streak_release_wins",
                "pause_below_risk_base",
                "dll_safety_margin",
                "max_trades_per_day",
                "max_consecutive_losses_per_day",
                "internal_max_micros",
                "kill_switch_mll_distance",
                "cushion_target_balance",
                "cap_guard_total_above_buffer",
                "consistency_day_stop_buffer_pct",
                "auto_flatten",
                "hard_flat",
                "windows",
                "no_entry_before_news_min",
                "news_flatten_before_min",
                "adverse_half_enabled",
                "adverse_half_at",
                "consistency_on_funded",
                "funded_consistency_pct",
                "funded_consistency_reference_min",
            )
        ),
        "drawdown_guard.mode",
        "drawdown_guard.runner_trail_r",
        "filters.model_fail_cooldown",
        "filters.trend.vwap",
        "filters.trend.ema200_5m",
        "filters.trend.utbot_5m",
        "filters.trend.squeeze_5m_15m",
        "strategy.noise",
        "strategy.ta_mgc_cfg.min_confidence",  # D84 (MGC research part of AI Duo)
        "strategy.ai_duo",  # D83
        "strategy.order_flow",  # D95 (paper only, UNVERIFIED)
        "strategy.order_flow_cfg.london.enabled",  # D253: London session (Order Flow card)
        "strategy.order_flow_cfg.london.gold",  # D257: gold in the London session (Order Flow card)
        "strategy.order_flow_cfg.his_hours",  # D257: Creamer's hours only (Order Flow card)
        "strategy.order_flow_cfg.fast_on",  # D253: Fast size, EVAL accounts only (Order Flow card)
        "strategy.order_flow_cfg.medium_on",  # D266: Medium size, EVAL accounts only (Order Flow card)
        "strategy.order_flow_cfg.ta_advisor",  # D109: TradingAgents advisor toggle (Order Flow page)
        "strategy.order_flow_cfg.ar_side_by_side",  # D160: AR Model beside NOISE on a different free account
        "strategy.ai_duo_cfg.markets",
        "strategy.ai_duo_cfg.windows",
        "strategy.ai_duo_cfg.accounts",
        "strategy.pm_fade",
        "strategy.jj_fpt",  # JJ F.P.T STRAT button (docs/JJ_FPT_RULES.md)
        "strategy.candace_ict",  # D149 CANDACE ICT SCALP button
        "strategy.mgc_noise_candace",  # D165 NOISE + CANDACE · MGC button (30-day yfinance test only)
        "strategy.candace_ict_cfg.london",
        "strategy.candace_ict_cfg.keep_all_sweeps",  # D154
        "strategy.bruni_structure",  # D148 BRUNI STRUCTURE button
        *(
            f"strategy.bruni_structure_cfg.{k}"
            for k in ("potential", "target_r", "autocorr_sizing", "regime_flip", "drawdown_shield")
        ),
        "strategy.okala_8020",  # D145 OKALA 8020 button
        "strategy.okala_8020_cfg.add_after_tp1",
        "strategy.okala_8020_cfg.max_adds",
        "strategy.conti_vwap",  # D147 CONTI VWAP button
        "strategy.conti_orb",  # D146 CONTI ORB button
        "strategy.conti_orb_cfg.rr",  # B5: 1 or 2 (validated)
        "strategy.gala_pa",  # D144 GALA PRICE ACTION button (docs/GALA_RULES.md)
        *(
            f"strategy.gala_pa_cfg.{k}"
            for k in (
                "use_open_level",
                "skip_news_first_hour",
                "stop_after_win",
                "one_account_per_trade",
                "trim_at_target",  # D152 D4/D5 half off at 2R + candle-by-candle runner stop
                "runner_trail_after_entry",  # D152 D5 [GAP]
            )
        ),
        *(
            f"strategy.jj_fpt_cfg.{k}"
            for k in (
                "sessions",
                "news_session",
                "small_room_tier",
                "adapt_fair_price",
                "htf_filter",
                "wick_rejection_filter",
                "funded_bos_only",
                "one_account_per_trade",
                "risk_pct_of_drawdown",
                "extend_under_trades",
                "combine_candles",
            )
        ),
        *(  # D122: dynamic trailing stop + cushion level controls (Strategy page; validated by the config models)
            f"strategy.{part}.{k}"
            for part, keys in (
                (
                    "dynamic_trail",
                    ("activate_r", "min_distance_ticks", "steps", "low_vol_percentile", "low_vol_mult", "k_floor"),
                ),
                (
                    "cushion",
                    (
                        "normal_min",
                        "reduce_min",
                        "minimal_min",
                        "reduce_size_minus",
                        "reduce_k_minus",
                        "minimal_k_minus",
                        "minimal_max_trades",
                    ),
                ),
            )
            for k in ("noise", "pm_fade", "ai_bias", "ai_duo", "order_flow", *keys)
        ),
        "strategy.high_risk",
        "strategy.suggested_size",  # D127: NOISE size Suggested (session 19, lowest bust) / As configured
        "strategy.noise_lock_alt",  # D132: NOISE lock trigger 100 pt (default) / alternative (80 pt, experimental)
        "strategy.eod_closed_balance",  # D137: EOD accounts — kill switch watches the closed balance only (default off)
        "strategy.fast_pass_150k",  # D156: 150K fast pass, EVAL accounts (default off; inert w/o its cfg)
        "strategy.fast_pass_25k",  # D157: 25K fast pass (same rules)
        "strategy.fast_pass_100k",  # D157: 100K fast pass (same rules)
        "strategy.fast_pass_50k",  # D162: 50K fast pass (same rules)
        "strategy.fast_pass_funded_day_stop",  # D180: 150K funded/live day stop (default off)
        "strategy.fast_pass_funded_day_stop_pct",  # D180: 30-33 % of the eval target
        "strategy.fast_pass_late_day",  # D166: 3rd edge (late-day momentum) inside the fast-pass cards
        "strategy.pm_fade_cfg.eval_off",  # D132 / I3: afternoon fade off on EVAL accounts (default on)
        "strategy.eval_size_s19",  # D133 / I1: Evaluation-Mode sizes capped at the session-19 lowest-bust sizes
        "strategy.preset",  # D82: NOISE strategy preset (config/strategy_presets.yaml)
        # D80: gate toggles shown on the Strategy page (all default OFF / unproven; each is a pure filter that can only block)  # noqa: E501
        "strategy.structure_filters.enabled",
        "strategy.structure_filters.ob_filter",
        "strategy.structure_filters.smt_filter",
        "strategy.structure_filters.mso_div_filter",
        "strategy.structure_filters.shadow_log",
        "strategy.ai_gate_min_accuracy",
        "strategy.advisor.mode",  # D151: TradingAgents advisor OFF | ADVISORY | GATE
        "strategy.advisor.skip_strategies",
        "trade_plan.min_stop_ticks",
        "behavior.min_hold_seconds",
        "reliability.feed_guard_enabled",
        "reliability.feed_warn_min",
        "reliability.feed_flatten_min",
        *(
            f"eval_mode.{k}"
            for k in (
                "risk_pct_by_score",
                "risk_pct_floor",
                "risk_pct_middle",
                "risk_pct_ceiling",
                "max_risk_usd",
                "warmup_trades",
            )
        ),
        "eval.consistency_max_day_pct",  # D155 (user): Lucid Pro eval 40 % or the bought 50 % option → day stop 48 %
        "fast_eval.ladder.enabled",  # D87 Fast Evaluation (EVAL only): each mechanism has its own switch + parameters
        "fast_eval.ladder.steps",
        "fast_eval.ladder.max_contracts",
        "fast_eval.harvest.enabled",
        "fast_eval.harvest.day_stop_pct_of_target",
        "fast_eval.early.enabled",
        "fast_eval.early.first_trades",
        "fast_eval.early.cushion_frac",
        "fast_eval.early.risk_pct",
        "fast_eval.early.extra_contracts",
        "fast_eval.quality_day.enabled",
        "fast_eval.quality_day.mode",
        "fast_eval.quality_day.trailing_days",
        "payouts.frequency",
        "payouts.skim_mode",
        "payouts.min_pct_of_cap",  # D65
        "payouts.min_sessions_between",
        "automation.auto_resume_after_recovery",
    }
)
# §11A Firm Rules (typed confirmation + note). Pillars stay out of both lists.
FIRM_KEYS_PREFIXES = ("purchase", "max_contracts", "eval.", "funded.", "live", "session", "behavior.", "instruments.")
FIRM_PHRASE = "UPDATE FIRM RULES"
EVAL_MODE_PHRASE = "ENABLE EVALUATION MODE"
FAST_EVAL_PHRASE = "ENABLE FAST EVALUATION"
FAST_PASS_PHRASES = {"FUNDED": "ENABLE FAST PASS FUNDED", "LIVE": "ENABLE FAST PASS LIVE"}  # D180


class SettingsError(ValueError):
    def __init__(self, errors: list[str], validation: Validation | None = None) -> None:
        super().__init__("; ".join(errors))
        self.errors, self.validation = errors, validation


def _set(raw: dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    cur = raw
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})  # optional sections (e.g. filters.trend) may be absent from older plan files
    cur[parts[-1]] = value


def _get(raw: dict[str, Any], dotted: str) -> Any:
    cur: Any = raw
    for p in dotted.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return None  # optional section absent from the plan file (model default applies)
        cur = cur[p]
    return cur


def _norm(v: Any) -> Any:
    """JSON-safe form of a YAML/Decimal value for storage and diffs (Decimals → str)."""
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, dict):
        return {str(k): _norm(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    return v


def _denorm(v: Any) -> Any:
    if isinstance(v, str):
        return Decimal(v) if v.replace(".", "", 1).lstrip("-").isdigit() else v
    if isinstance(v, dict):
        return {(int(k) if k.isdigit() else k): _denorm(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_denorm(x) for x in v]
    return v


@dataclass
class Effective:
    rules: RulesConfig
    standard_version: int
    firm_version: int
    eval_mode_on: bool
    verified_paths: list[str]
    fast_eval_on: bool = False
    fast_pass_funded_on: bool = False  # D180
    fast_pass_live_on: bool = False  # D180
    notice: str | None = None  # D175: banner when a stored invalid strategy combination was loaded as MAIN only


def latest(s: Session, kind: str) -> RiskProfile | None:
    return s.execute(
        select(RiskProfile)
        .where(RiskProfile.kind == kind, RiskProfile.active)
        .order_by(RiskProfile.version.desc())
        .limit(1)
    ).scalar_one_or_none()


def latest_firm(s: Session) -> RuleProfile | None:
    return s.execute(select(RuleProfile).order_by(RuleProfile.version.desc()).limit(1)).scalar_one_or_none()


REMOVED_SETTING_KEYS = frozenset(
    {"strategy.noise_ai_split", "strategy.noise_ai_split_share"}  # D174
    | {"strategy.ai_bias", "strategy.ai_duo_cfg.vt_min_conf"}  # D252: "AI only" retired, Vibe-Trading removed
    | {  # D247: AMT+, ATR-zone and IMRE auction order-flow strategies removed
        f"strategy.order_flow_cfg.{k}"
        for k in ("amt.enabled", "amt.balance_mode", "zone_atr.enabled", "zone_atr.modes", "zone_atr.a_plus_only",
                  "zone_atr.dead_zone_filter", "zone_atr.last_minutes_filter", "zone_atr.price_change_confirm",
                  "zone_atr.tick_filter", "auction.enabled")
    }
)  # fmt: skip


def merged_raw(base: LoadedRules, firm: dict[str, Any], mine: dict[str, Any]) -> dict[str, Any]:
    raw = copy.deepcopy(load_yaml_decimal(base.source_text))
    for k, v in {**firm, **mine}.items():
        if k in REMOVED_SETTING_KEYS:
            continue  # D174: saved toggles of removed strategies are ignored, never a crash
        _set(raw, k, _denorm(v))
    user_max = str(mine.get("internal.max_trades_per_day", ""))
    if user_max.isdecimal():  # D252: Order Flow's own daily cap may never raise a limit the user set (bad value: 422)
        own = _get(raw, "strategy.order_flow_cfg.max_per_day")
        _set(raw, "strategy.order_flow_cfg.max_per_day", min(int(own if own is not None else 4), int(user_max)))
    return raw


def build(raw: dict[str, Any]) -> tuple[RulesConfig, Validation]:
    try:
        cfg = RulesConfig.model_validate(raw)
    except ValidationError as e:  # also wraps the config's own structural ValueErrors
        raise SettingsError([f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()]) from e
    v = validate(cfg)
    if not v.ok:
        raise SettingsError(v.errors, v)
    return cfg, v


def effective(s: Session, base: LoadedRules, apply_firm: bool = True) -> Effective:
    """apply_firm=False (D168): Risk-page firm overrides belong to the ACTIVE plan only; another plan used by an
    account is built from its own yaml + the household My Settings / Lab layers."""
    std, firm, ev = latest(s, "standard"), latest_firm(s), latest(s, "evaluation")
    fe = latest(s, "fast_eval")
    fpf, fpl = latest(s, "fast_pass_funded"), latest(s, "fast_pass_live")
    lab = latest(s, "lab")  # §17: approved Lab tunables (separate layer; My Settings never contain these keys)
    mine = {**(lab.settings if lab else {}), **(std.settings if std else {})}
    use_firm = firm if apply_firm else None
    fo = use_firm.body_overrides() if use_firm else {}
    cfg, _ = build(merged_raw(base, fo, mine))
    fixed = enforce_one_choice(mine, cfg)  # D167: pre-D167 saves with 2+ choices ON load with the extras OFF
    notice = None
    if fixed is not mine:
        notice = fallback_notice(mine, fixed)
        mine = fixed
        cfg, _ = build(merged_raw(base, fo, mine))
    verified = list(use_firm.verified_paths) if use_firm else []
    return Effective(
        cfg,
        std.version if std else 0,
        firm.version if firm else 0,
        bool(ev.settings.get("enabled")) if ev else False,
        verified,
        fast_eval_on=bool(fe.settings.get("enabled")) if fe else False,
        fast_pass_funded_on=bool(fpf.settings.get("enabled")) if fpf else False,
        fast_pass_live_on=bool(fpl.settings.get("enabled")) if fpl else False,
        notice=notice,
    )


# D167: Strategy buttons are ONE-ON-AT-A-TIME (tightening only: fewer things trade). choice -> strategy.* attributes;
# sub-options (late-day, fast-pass sizes, pm_fade, order-flow AR) are not choices of their own.
STRATEGY_CHOICES: dict[str, tuple[str, ...]] = {
    "main_noise_candace": ("noise", "candace_ict"),
    "order_flow": ("order_flow",),
    "ai_duo": ("ai_duo",),
    "jj_fpt": ("jj_fpt",),
    "gala_pa": ("gala_pa",),
    "conti_orb": ("conti_orb",),
    "conti_vwap": ("conti_vwap",),
    "okala_8020": ("okala_8020",),
    "bruni_structure": ("bruni_structure",),
}


COMBINED_CHOICE = "main_fast_pass_order_flow"  # D175: the ONLY legal way MAIN and Order Flow run together
AR_SBS_KEY = "strategy.order_flow_cfg.ar_side_by_side"
def strategy_choices_on(strategy: Any) -> list[str]:
    """The strategy choices that are ON. MAIN (NOISE / CANDACE) + Order Flow + ar_side_by_side ON together is ONE legal
    choice (D175 COMBINED_CHOICE, listed first); MAIN + Order Flow without it are two choices (= illegal)."""
    on = []
    combined = (
        bool(strategy.noise or strategy.candace_ict)
        and bool(strategy.order_flow)
        and bool(strategy.order_flow_cfg.ar_side_by_side)
    )
    if combined:
        on.append(COMBINED_CHOICE)
    for c, attrs in STRATEGY_CHOICES.items():
        if combined and c in ("main_noise_candace", "order_flow"):
            continue
        if any(bool(getattr(strategy, a)) for a in attrs):
            on.append(c)
    return on


def enforce_one_choice(mine: dict[str, Any], cfg: RulesConfig) -> dict[str, Any]:
    """D167 for stored settings (rollback, load of pre-D167 saves): keep the first ON choice (the combined choice, else
    STRATEGY_CHOICES order) and switch the others OFF. MAIN + Order Flow without the D175 combined switch falls back to
    MAIN only. Tighten-only; returns `mine` unchanged when <= 1 is ON."""
    on = strategy_choices_on(cfg.strategy)
    if len(on) <= 1:
        return mine
    out = dict(mine)
    for c in on[1:]:
        for a in STRATEGY_CHOICES[c]:
            out[f"strategy.{a}"] = False
    return out


def fallback_notice(mine: dict[str, Any], fixed: dict[str, Any]) -> str | None:
    """Banner text when a stored invalid combination was loaded with the extras switched OFF (D167 / D175)."""
    off = sorted(k.removeprefix("strategy.") for k, v in fixed.items() if v is False and mine.get(k) is not False)
    return (
        f"Stored settings had two strategy choices ON; turned OFF: {', '.join(off)} (only MAIN stays; D167/D175)."
        if off
        else None
    )


def save_my_settings(
    s: Session,
    base: LoadedRules,
    clock: Clock,
    author: str,
    changes: dict[str, Any],
    note: str,
    confirm_over_11: bool = False,
) -> tuple[RiskProfile, Validation]:
    bad = sorted(set(changes) - MY_SETTINGS_KEYS)
    if bad:
        raise SettingsError([f"not editable in My Settings: {', '.join(bad)}"])
    cur = latest(s, "standard")
    firm = latest_firm(s)
    merged = {**(cur.settings if cur else {}), **{k: _norm(v) for k, v in changes.items()}}
    cfg, v = build(merged_raw(base, firm.body_overrides() if firm else {}, merged))
    was = strategy_choices_on(effective(s, base).rules.strategy)
    touched = {a for c in STRATEGY_CHOICES.values() for a in c if changes.get(f"strategy.{a}") is True}
    on = strategy_choices_on(cfg.strategy)
    if COMBINED_CHOICE in on and changes.get(AR_SBS_KEY) is not True and COMBINED_CHOICE not in was:
        # D175: MAIN + Order Flow together only by choosing the combined button (it sets ar_side_by_side ON itself)
        raise SettingsError(
            [f"MAIN and Order Flow run together only as the combined choice (D175); ON: {', '.join(on)}"], v
        )
    if touched and len(on) > 1:
        raise SettingsError([f"only one strategy button may be ON at a time (D167); ON: {', '.join(on)}"], v)
    std_over_11 = any(
        p > Decimal("0.11") for p in (cfg.internal.risk_pct_ceiling, *cfg.internal.risk_pct_by_score.values())
    )
    if std_over_11 and not confirm_over_11:
        raise SettingsError(["standard risk above 11% needs a second confirmation"], v)
    before = merged_raw(base, firm.body_overrides() if firm else {}, cur.settings if cur else {})
    diff = {k: {"from": _norm(_get(before, k)), "to": _norm(v2)} for k, v2 in changes.items()}
    version = (s.execute(select(func.max(RiskProfile.version)).where(RiskProfile.kind == "standard")).scalar() or 0) + 1
    if cur:
        cur.active = False
    row = RiskProfile(
        kind="standard", version=version, settings=merged, author=author, note=note, diff=diff, active=True
    )
    s.add(row)
    audit.record(s, clock, author, "risk.settings_saved", f"standard v{version}", {"diff": diff, "note": note})
    s.flush()
    return row, v


def rollback(s: Session, base: LoadedRules, clock: Clock, author: str, version: int) -> RiskProfile:
    target = s.execute(
        select(RiskProfile).where(RiskProfile.kind == "standard", RiskProfile.version == version)
    ).scalar_one_or_none()
    if target is None:
        raise SettingsError([f"no My Settings version {version}"])
    firm = latest_firm(s)
    settings = dict(target.settings)
    cfg, _ = build(merged_raw(base, firm.body_overrides() if firm else {}, settings))  # still valid today?
    settings = enforce_one_choice(settings, cfg)  # D167: never restore two strategy choices ON
    cur = latest(s, "standard")
    if cur:
        cur.active = False
    nv = (s.execute(select(func.max(RiskProfile.version)).where(RiskProfile.kind == "standard")).scalar() or 0) + 1
    row = RiskProfile(
        kind="standard",
        version=nv,
        settings=settings,
        author=author,
        note=f"rollback to v{version}",
        diff={"rollback_to": version},
        active=True,
    )
    s.add(row)
    audit.record(s, clock, author, "risk.rollback", f"standard v{nv}", {"to": version})
    s.flush()
    return row


def set_eval_mode(
    s: Session, clock: Clock, author: str, enabled: bool, phrase: str, has_eval_accounts: bool
) -> RiskProfile:
    if enabled and not has_eval_accounts:
        raise SettingsError(["no EVAL accounts — Evaluation Mode applies to EVAL accounts only"])
    if enabled and phrase != EVAL_MODE_PHRASE:
        raise SettingsError([f'type "{EVAL_MODE_PHRASE}" to enable'])
    cur = latest(s, "evaluation")
    if cur:
        cur.active = False
    nv = (s.execute(select(func.max(RiskProfile.version)).where(RiskProfile.kind == "evaluation")).scalar() or 0) + 1
    row = RiskProfile(
        kind="evaluation",
        version=nv,
        settings={"enabled": enabled},
        author=author,
        note="enable" if enabled else "disable",
        diff={"enabled": enabled},
        active=True,
    )
    s.add(row)
    audit.record(s, clock, author, "risk.eval_mode", "global", {"enabled": enabled})
    s.flush()
    return row


def set_fast_eval(
    s: Session, clock: Clock, author: str, enabled: bool, phrase: str, has_eval_accounts: bool
) -> RiskProfile:
    """D87: same pattern as Evaluation Mode — typed phrase to enable, one click to disable, EVAL accounts only."""
    if enabled and not has_eval_accounts:
        raise SettingsError(["no EVAL accounts — Fast Evaluation applies to EVAL accounts only"])
    if enabled and phrase != FAST_EVAL_PHRASE:
        raise SettingsError([f'type "{FAST_EVAL_PHRASE}" to enable'])
    cur = latest(s, "fast_eval")
    if cur:
        cur.active = False
    nv = (s.execute(select(func.max(RiskProfile.version)).where(RiskProfile.kind == "fast_eval")).scalar() or 0) + 1
    row = RiskProfile(
        kind="fast_eval",
        version=nv,
        settings={"enabled": enabled},
        author=author,
        note="enable" if enabled else "disable",
        diff={"enabled": enabled},
        active=True,
    )
    s.add(row)
    audit.record(s, clock, author, "risk.fast_eval", "global", {"enabled": enabled})
    s.flush()
    return row


def set_fast_pass_stage(
    s: Session, clock: Clock, author: str, stage: str, enabled: bool, phrase: str, has_accounts: bool, live_gates_ok: bool
) -> RiskProfile:
    """D180: per-stage fast-pass switch (FUNDED / LIVE), default OFF. Typed phrase to enable, one click to disable.
    LIVE can only be turned on while every live gate already passes (live_gates_ok); it never bypasses one."""
    if stage not in FAST_PASS_PHRASES:
        raise SettingsError(["stage must be FUNDED or LIVE"])
    if enabled and not has_accounts:
        raise SettingsError([f"no {stage} accounts - this switch applies to {stage} accounts only"])
    if enabled and stage == "LIVE" and not live_gates_ok:
        raise SettingsError(["LIVE gates are not all passing (Live-Readiness Checklist): Fast Pass LIVE stays OFF"])
    if enabled and phrase != FAST_PASS_PHRASES[stage]:
        raise SettingsError([f'type "{FAST_PASS_PHRASES[stage]}" to enable'])
    kind = f"fast_pass_{stage.lower()}"
    cur = latest(s, kind)
    if cur:
        cur.active = False
    nv = (s.execute(select(func.max(RiskProfile.version)).where(RiskProfile.kind == kind)).scalar() or 0) + 1
    row = RiskProfile(
        kind=kind,
        version=nv,
        settings={"enabled": enabled},
        author=author,
        note="enable" if enabled else "disable",
        diff={"enabled": enabled},
        active=True,
    )
    s.add(row)
    audit.record(s, clock, author, f"risk.{kind}", "global", {"enabled": enabled, "applies_to": "next NEW trade only"})
    s.flush()
    return row


def save_firm_rules(
    s: Session,
    base: LoadedRules,
    clock: Clock,
    author: str,
    changes: dict[str, Any],
    verify: list[str],
    phrase: str,
    note: str,
) -> RuleProfile:
    if phrase != FIRM_PHRASE:
        raise SettingsError([f'type "{FIRM_PHRASE}" to confirm'])
    if not note.strip():
        raise SettingsError(["a note is required"])
    bad = sorted(k for k in changes if not k.startswith(FIRM_KEYS_PREFIXES))
    unknown_verify = sorted(set(verify) - set(base.verify_paths))
    if bad or unknown_verify:
        raise SettingsError([f"not a firm rule: {', '.join(bad + unknown_verify)}"])
    cur = latest_firm(s)
    overrides = {**(cur.body_overrides() if cur else {}), **{k: _norm(v) for k, v in changes.items()}}
    std = latest(s, "standard")
    build(merged_raw(base, overrides, std.settings if std else {}))
    verified = sorted(set(cur.verified_paths if cur else []) | set(verify))
    nv = (cur.version if cur else 0) + 1
    row = RuleProfile(
        version=nv, body=RuleProfile.encode_overrides(overrides), verified_paths=verified, author=author, note=note
    )
    s.add(row)
    audit.record(
        s, clock, author, "rules.firm_updated", f"v{nv}", {"changes": overrides, "verified": verify, "note": note}
    )
    s.flush()
    return row


# ---------- Impact Preview (§11) ----------
def losses_to_pause(
    start: Decimal, first_pct: Decimal, then_pct: Decimal, cap: Decimal | None, pause_below: Decimal
) -> int:
    base, n = start, 0
    pct = first_pct
    while base >= pause_below and n < 100:
        loss = money(pct * base)
        loss = min(loss, cap) if cap is not None else loss
        base -= loss
        n += 1
        pct = then_pct
    return n


def impact_preview(cfg: RulesConfig, kind: str) -> dict[str, Any]:
    cap: Decimal | None
    if kind == "evaluation":
        c, bases, stage = cfg.eval_mode, (Decimal(1000), Decimal(750), Decimal(500)), "EVAL"
        tiers, floor, ceiling, cap = c.risk_pct_by_score, c.risk_pct_floor, c.risk_pct_ceiling, c.max_risk_usd
    else:
        i = cfg.internal
        bases, stage = (Decimal(1000), Decimal(2000), Decimal(3000)), "FUNDED"
        tiers, floor, ceiling, cap = i.risk_pct_by_score, i.risk_pct_floor, i.risk_pct_ceiling, i.max_risk_usd

    def usd(p: Decimal, b: Decimal) -> str:
        x = money(p * b)
        return str(min(x, cap) if cap is not None else x)

    margin = cfg.internal.dll_safety_margin
    l1, l2, _ = dll_two_loss_test(Decimal(1000), ceiling, floor, cap, margin)
    big = max_base_for_stage(cfg, stage)
    b1, b2, btotal = dll_two_loss_test(big, ceiling, floor, cap, margin)
    return {
        "kind": kind,
        "risk_by_tier": {str(b): {str(s): usd(p, b) for s, p in sorted(tiers.items())} for b in bases},
        "worst_day_at_1000": str(money(l1 + l2)),
        "dll_test_at_max_base": {
            "base": str(big),
            "loss1": str(b1),
            "loss2": str(b2),
            "total": str(btotal),
            "dll": str(cfg.eval.daily_loss_limit),
        },
        "losses_to_pause_from_1000": losses_to_pause(
            Decimal(1000), ceiling, floor, cap, cfg.internal.pause_below_risk_base
        ),
        "monte_carlo": None,  # P(pass ≤15/≤20 sessions), P(MLL hit) need backtest data — Phase 8
        "monte_carlo_note": "Available after the Phase 8 backtest has data.",
    }


def fast_eval_preview(cfg: RulesConfig, plan: str) -> dict[str, Any]:
    """D87 Impact Preview: which mechanisms are switched on with which numbers, the unchanged safety limits, and the
    study's expected pass/bust change for this plan (config/fast_eval_study.yaml). Never invents numbers."""
    import yaml

    from app.settings import REPO_ROOT

    study = yaml.safe_load((REPO_ROOT / "config" / "fast_eval_study.yaml").read_text())
    f = cfg.fast_eval
    plans = study.get("plans") or {}
    row = plans.get(plan)
    return {
        "mechanisms": {
            "ladder": {
                "enabled": f.ladder.enabled,
                "steps": [s.model_dump() for s in f.ladder.steps],
                "max_contracts": f.ladder.max_contracts,
            },
            "harvest": {
                "enabled": f.harvest.enabled,
                "day_stop_pct_of_target": f.harvest.day_stop_pct_of_target,
                "day_stop_usd": str(money(f.harvest.day_stop_pct_of_target / Decimal(100) * cfg.eval.profit_target)),
            },
            "early": f.early.model_dump(),
            "quality_day": f.quality_day.model_dump(),
        },
        "unchanged": [
            "kill switch",
            "daily and maximum loss limits",
            "day stops (can only be tightened)",
            "pause floor",
            "hedge / news / flat rules",
            "entry gates",
            "R:R window",
            "consistency cap",
        ],
        "study": {
            "status": study.get("status", "pending"),
            "plan": plan,
            "notice": study.get("notice", ""),
            "source": study.get("source", ""),
            "baseline": row.get("baseline") if row else None,
            "fast": row.get("fast") if row else None,
            "note": (row.get("note") if row else None) or "",
        },
        "mechanism_notes": study.get("mechanism_notes") or {},
    }


D252_MARKER = "migration.d252_order_flow"


def make_order_flow_main(s: Session, base: LoadedRules, clock: Clock) -> bool:
    """D252 one-time migration for existing installs: save a new My Settings version with Order Flow ON and every other
    main strategy choice (NOISE, CANDACE, ...) OFF. Marked done, so the user's later choices are never overridden. An
    install without saved My Settings needs nothing: the plan yaml already says so. True = a version was saved."""
    from app.automation.state import get_setting, set_setting

    if get_setting(s, D252_MARKER):
        return False
    cur = latest(s, "standard")
    if cur is not None:
        changes: dict[str, Any] = {f"strategy.{a}": False for attrs in STRATEGY_CHOICES.values() for a in attrs}
        changes["strategy.order_flow"] = True
        if cur.settings.get("strategy.preset"):
            changes["strategy.preset"] = None  # a NOISE preset would switch NOISE back on over this choice
        changes[AR_SBS_KEY] = False
        save_my_settings(
            s, base, clock, "system", changes, "D252: Order Flow is now the main strategy", confirm_over_11=True
        )
    set_setting(s, D252_MARKER, "done", clock.now())
    s.commit()
    return cur is not None
