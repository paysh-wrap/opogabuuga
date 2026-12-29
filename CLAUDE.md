# CLAUDE.md — Paytience (read at the start of EVERY session)

Automated confluence trading app for 1–5 Lucid Trading LucidDaily 25K accounts.
Purchase profile: EOD drawdown | DLL ON | Consistency 40% | Weekly payouts.
Full spec: `docs/MASTER_PROMPT_v9.2.md` (binding; added 2026-11-06 from the user's text + screenshots; §24.7+ missing). This file is the condensed contract.

## How we work
- Priorities: firm-rule compliance > capital safety > correctness > working UI > readability.
- Build phase by phase (spec §22). After each phase: run ALL tests, show results, list open questions, STOP for approval.
- One phase per branch (`phase-N`), small commits, plan mode per phase, never commit secrets.
- Ask before guessing on money, rules, credentials, broker APIs, data sources.
- Never weaken a safety check to make a test pass. `Decimal` for every price and money value.
- Code names/signatures in the spec are binding contracts.
- Rule numbers live ONLY in `config/rules/lucid_daily_25k.yaml` + DB (editable via validated Risk UI). Hardcoded rule value = bug. `# VERIFY` values show a gold badge until confirmed.
- engine/, management/, risk/, phases/ are PURE (no I/O, injected Clock). Live, paper, replay, backtest and shadow call the SAME code.

## Non-negotiables (§1)
1. Never automate/scrape TradingView or Lucid websites. Live signals ONLY via TradingView webhooks. Playwright tests OUR app only.
2. Never persist passwords. Encrypted tokens only (OS keychain preferred), memory-only credential modal.
3. Lucid has no API. Lucid account = Tradovate account ID + rule profile + stage (EVAL/FUNDED/LIVE). "Lucid" button just opens their dashboard.
4. Never disguise automation as manual trading.
5. Default PAPER. LIVE needs Settings toggle + typed "I ACCEPT LIVE RISK" + Live-Readiness Checklist (D186, user 2026-12-03: the `PAYTIENCE_ALLOW_LIVE` env flag is removed).
6. Respect script licenses; keep attribution; non-commercial → "PERSONAL USE ONLY". Never touch protected code.
7. Never hedge. Household-wide EQUITY_INDEX direction lock across accounts/profiles/instruments → Skip("HEDGE_LOCK"). Max 1 open position per account — exceptions D145 and D181. D181 (user-approved 2026-11-24, default OFF, UNVERIFIED): only in the option MAIN FAST PASS + ORDER FLOW, Order Flow (max 2 micros) may sit beside the main NOISE/CANDACE position on the SAME account, same direction only, total micros within the account cap, combined open risk within the account's risk limits. D145: OKALA 8020 may add same-direction contracts to its own position once the stop is at break even, inside one trade's risk cap, ≤ max_adds (risk/add_to_winners.py). D184 (user-approved 2026-11-25, default OFF, UNVERIFIED): the MGC add-on (NOISE + CANDACE + late-day on MGC, fixed 1 micro each) may hold ONE MGC position beside the main MNQ position (different instruments; max 1 MGC per account; METALS direction lock across accounts; MNQ 4/4/4 via the plan's `with_mgc` row; no split risk, Lucid account-level stops flatten both). D139: a reversal is skipped until the old position is confirmed flat (exit fill seen) — by design, never "fix" it.
8. No silent failures: error → block new entries + log + UI banner + notify.
9. Lab may NEVER modify a Pillar (§17.1) — enforced by registry + tests + pillar-module hash.
10. Evaluation Mode applies ONLY to stage EVAL — never FUNDED/LIVE. Enforced in pure risk code + tests.
11. External-positions attestation required each session before arming.

## Confluence engine (§6)
- LunqFX Fractal = WHERE/WHAT (direction, INVALID→stop anchor, T2→target). MSO = WHEN/WHETHER. TradingAgents = WHICH SIDE TODAY. Phase/Guard/Risk = WHETHER + HOW. None triggers alone.
- C2 sweeps C1 LOW + closes inside → LONG; sweeps C1 HIGH → SHORT. "C2 closes back inside C1" = ON (pillar). CISD counts only if printed before C2 close.
- State: IDLE→SWEEP→CONFIRMED→ARMED→ENTERED→MANAGING→RESOLVED(TP|STOP|BE|TRAIL|TIME|STRUCT|MODEL_FAILED|EXPIRED|CANCELLED)→IDLE.
- One entry per model (model_key = symbol+profile+c1_time_ms). Model-fail cooldown: 3 consecutive MODEL_FAILED → profile paused 5 sessions (user setting).
- MSO events timestamped at CONFIRMATION bar (pivot + right bars), never the pivot bar. Closed bars only, no lookahead.
- Gates (all at entry-bar close): G1 window/news/feed/halt/cooldown · G2 bias · G3 model valid + C1 range ≥ c1_min_range_atr×HTF ATR(14) · G4 MSO structure agrees · G5 CHoCH/BoS after sweep · G6 no opposing div · G7 valid TradePlan · G8 Phase+Guard+Risk+consistency+hedge approve.
- Score (sizing only), normalized to 100; < min_score(60) → no trade; NEUTRAL bias needs ≥ 75. Every skip stores a reason code.
- Profiles: TIGHT 1m→15m (risk base < $1,500), STD 5m→1H (≥ $1,500). MNQ core; MES only after §16.6 gate.

## TradePlan (§7) — R:R 1.75–3.0 [Pillar; D35 user-approved 1.75 min]
stop = invalid − sign×buffer, tick-rounded away from entry; skip STOP_INVALID / STOP_TOO_TIGHT / RR_BELOW_MIN; TP = min(T2, 3R) rounded toward entry; recheck ≥ rr_min after rounding. After a fill: rebuild with fill price; outside rr_min–3R → flatten "RR_INVALID_AFTER_FILL".

## Drawdown Guard (§8) [Pillar]
- auto: ON only if drawdown_type == intraday AND MLL not locked. EVAL (EOD) → OFF.
- ON: 2 brackets (leg A = ceil(n/2) TP at 50% of TP; leg B TP full); leg A fill → leg B stop to BE (entry + fee_cover_ticks); runner trail ≤ 2R, ratchet only. Min 2 contracts. Stop-modify failure → flatten + pause.
- OFF: 1 bracket full size, min 1 contract. Trade keeps its mode until closed.
- Early exits (C3 close, MSO CHoCH against) only before +1R / partial.

## Risk engine (§9) — 100% coverage
- risk_base = equity incl. open P&L − current MLL. cfg = effective_risk_cfg(acct, base_cfg, eval_cfg).
- Tiers standard 60–74→7%, 75–89→9%, ≥90→11%. Eval Mode 10/12/14%, max_risk_usd $140, warmup 10.
- Ceiling only if: first trade today AND last closed not a loss AND not streak-floor AND trades_in_stage ≥ warmup; else middle.
- Force floor: losses_today>0 | today_net_r ≥ 2R | dd_from_peak_base ≥ 20% | in warmup | after 4 consecutive losses (until 2 wins).
- size_contracts: per = stop_ticks×tick_value + fee_rt + slip_ticks×tick_value; n = min(risk//per, firm_max, internal_max); < min_qty → STOP_TOO_WIDE.
- Day stop: 2 consecutive losses | risk + margin > DLL remaining | max trades | (EVAL) today's profit ≥ consistency day stop.
- Pause account: risk_base < $500. Kill switch: within $50 of MLL on Pro plans (D71; `internal.kill_switch_mll_distance` 50 in lucid_pro_{25k,50k,100k,150k}.yaml) and $100 on Flex/Daily (rule files), or any breach (checked every P&L update, incl. intraday on EOD accounts).
- Hold rule (D8): app-initiated exits wait ≥ 6 s; protective exits (stop, TP leg, kill switch, breach, news, flat) never wait. Warn at 20% of profit from ≤ 5 s holds (Lucid limit 50%).

## Phase engine + MLL (§10)
- update_mll: intraday trails always; EOD trails only on the once-per-session EOD call with settled balance; lock when peak ≥ lock_trigger.
- EVAL: target $1,250, 40% consistency, ≥3 profitable days, $1,000 EOD DD (MLL 24,000 → lock 25,100 at EOD peak 26,100), DLL $600, news blacked out. Pass → auto-disarm "PASSED – awaiting Lucid", Eval Mode auto-OFF.
- FUNDED: default EOD drawdown (D9; per-account intraday supported) until 26,100 → locked 25,100; DLL $600; news = HARD BREACH (flat 1 min before → 1 min after); $6,000 day → live move.
- LIVE: per config (VERIFY). Any account LIVE → block household sim accounts.
- Stage change away from EVAL → Eval Mode forced OFF + audit + notify. Inactivity alert at 21 days.

## Evaluation Mode (§11C)
Changes ONLY tiers/floor/middle/ceiling (10/12/14), warmup 10, max_risk_usd 140. Never changes gates, score, R:R, guard, DLL/MLL, day stops, lock-in, kill switch, pause floor, bounds, hedge/news/flat rules. No martingale, no pace escalation. Enable = Impact Preview + typed "ENABLE EVALUATION MODE"; disable = one click. Applies to next NEW trade. Auto-OFF on PASSED/stage change/reclassification.
Consistency guard (EVAL): cap 40%×1,250 = $500; day stop 38%×1,250 = $475 (D138; was 35%); reduce contracts to fit cap else Skip("CONSISTENCY_CAP").

## Automation (§13) & Payouts (§14)
- Modes OFF | SEMI-AUTO | FULL-AUTO. Starts OFF. First-sessions SEMI warm-up REMOVED (D200, user 2026-12-08; `automation.semi_auto_sessions_per_stage: 0`). FULL still refused in conservative mode (no position read-back).
- Pre-flight 09:25: broker, token >2 h, heartbeat, calendar, bias, VERIFY (LIVE), reconciled, no orphans, attestation, clock drift <2 s. Fail → OFF + banner.
- Kill switch / mismatch / hedge / stop-modify pauses NEVER auto-resume.
- Flatten: news −2 min; auto 16:40; hard flat 16:44 ET.
- Payouts weekly Fri 17:05: balance ≥ 28,600 → sweep to 28,100; else if locked & skim=half → 50% of week profit if ≥ $500 and leaves ≥ 26,100; else none. Submitted → trading blocked until processed. Never leave balance < $26,100.

## Lab (§17)
Tunables only within §17.2 bounds; walk-forward + guards; challenger in SHADOW ≥10 sessions/20 trades; user approval; apply at 18:00; max 1 per 14 days; auto-rollback. Never touches pillars, eval_mode, cooldown, lock-in, payout keys.

## UI (§18)
"Paytience" on every page; tab "Paytience · <Page>". Font colors blue/gold only (theme.ts). Red/green only as small badges; P&L uses ▲/▼ + sign. No mock data in pages.

## Commands
`make install` · `make keys` · `make create-admin` · `make migrate` · `make dev` (API+UI :8000) · `make web` (Vite :5173)
`make test` · `make lint` · `make typecheck` · `make e2e` (scratch DB + temp admin) · `make e2e-live` (E2E_PASSWORD=…) · `make check` · `make up` (Docker)
Web server with own domain (D140, docs/DEPLOY.md): `make server-setup` (once, on the cloud server) · `make server-up` · `make server-update` · `make server-logs` · `make server-backup`
TradingAgents runs ONLY in `.venv-ta` via `app/bias/ta_runner.py` (subprocess JSON). Never import it in the API process.
Pending proposals: docs/IMPROVEMENTS.md (build nothing there without approval). Decisions: docs/DECISIONS.md.

## Approved changes (see docs/DECISIONS.md — these override the master prompt)
- D1/D192: tradable instruments ONLY MNQ (core) + MGC (user 2026-12-03); MES/MYM removed (D191/D192), kept only in their hedge groups. METALS super-group for MGC.
- D2: morning window 06:45–11:30 ET; calendar 06:00, bias 06:10, pre-flight 06:40.
- D3: API Keys page; keys write-only, encrypted, never logged/returned.
- D7: 1:1 mode (user toggle): TP 1R; 50% off at 0.75R then BE; 1 contract → lock +0.30R at 0.75R; 3 losses/day;
  4th–5th trade only on a ≥3-win streak (4th loss ends day); never over consistency; own backtest gate first.
- D8: hold ≥ 6 s for app exits; protective exits never wait. D9: funded default EOD, intraday supported per account.
- D10–D15: 09:30–09:35 excluded; indicators spec-derived (LIVE gated on parity); alert id ends -DIRECTION;
  heartbeat carries mso snapshot; HARD vs TRANSIENT gates, expiry 6 bars / half C3, cooldown resets on T1.
- Code map: indicators/ (pure, Decimal) · engine/{trade_plan,scoring,filters,confluence,state_machine,market_state}
  (pure) · risk/{risk_base,tiers,eval_mode,sizing,consistency,hedge_lock,checks,validation} (pure, 100% cov) ·
  management/{drawdown_guard,exits} · phases/{mll_tracker,phase_engine,transitions} (pure, 100% cov) ·
  risk/{settings_store,holder} (versioned settings; app.state.rules = RulesHolder) · signals/{service,stats} ·
  webhook/ · api/{routes,webhook,signals,risk}.
- `make test` fails below 100% coverage on risk/, management/, phases/ (§9). Never lower the bar to pass.
- User prefs: all subagents on Sonnet at MEDIUM effort (Agent calls: model sonnet, effort medium — user 2026-11-10); the main session on Opus 5.5 at LOW effort (set by the user with /model, not by the agent). ALL backtesting/simulation runs go to agents — the main session plans, checks and integrates. Focus MGC + MNQ futures only (no spot). Intraday > scalping. UI modes: Scalping,
  Intraday, Low risk, 1:1. Target 3–5 trades/day total (MGC 2–4). Never break Lucid rules.
- D42 (user 2026-11-06): MNQ OFF in all Pro/Flex plans — MGC only. D43: Scalp + 1:1 RETIRED (lost money after D39);
  risk/low_risk.retire_short_modes forces them off; UI options removed. Kept: Intraday + Lower risk.
- D44: trend switches filters.trend {vwap, ema200_5m, utbot_5m} (indicators/trend.py, from heartbeat bars; default OFF;
  Risk page). User wants R:R ≥ 1.75 with a higher win rate — test any change at 1.75R before proposing it.
- Data: Databento MGC must be MGC.v.0 (volume roll). MGC.c.0 follows illiquid serial months → broken backtests.
- SAVE RULE (user, binding): nothing may ever be lost. After EVERY commit or finished backtest: write results to
  docs/results/, commit, rebuild the bundle and republish the handoff artifact
  (https://claude.ai/artifact/E8MC18AtXmQgXpEe4utCku: HANDOFF.md + source snapshot). Push to GitHub
  paysh-wrap/opogabuuga (the git remote and the desktop updater use it). Focus: Intraday MGC (never lower its win rate).
- WIN-RATE RULE (user, binding, 2026-11-06, updated by D49): MAIN STRATEGY = D49 "trend-aligned 1.5–2.5R" on MGC +
  MNQ + MES (rr 1.5–2.5, no 1R targets, UT Bot 5m + EMA200 5m must agree, full windows; config refuses rr_min < 1.5).
  Never add anything that lowers its measured win rate/profit; only add a change measured to improve it on HELD-OUT
  data (pick on 2019–2023, judge on 2024–2026; engine-confirm with research.py + combo_markets.py). Old "58%" plan
  (D36/D37, 84% of trades < 1.75R — Results Q) lost $1,201 on 2 years. TradingAgents = G2 bias, user key not yet
  connected; at realistic accuracy it adds ~1–2 pts win rate but halves trades (D49). Vibe Trading: not in the repo —
  ask the user what it is before building. Squeeze (D45) failed → stays OFF. MNQ is ON again (D49 supersedes D42).
- D55 (user 2026-11-09): strategy BUTTONS (Strategy page, My Settings strategy.*): NOISE = verified noise-area momentum on
  MNQ RTH (engine/noise.py, signals/strategy_service.py, fixed 1 micro, 1% emergency stop, hourly band/VWAP exits, flat
  16:00) ON in Pro/Flex; LunqFX removed (D105); Opening-drive removed (D107). MGC OFF. Focus
  Lucid Pro 25K. AI bias advisory until the ledger proves ≥ 70% (bias/ledger.py). Research + numbers:
  docs/results/2026-11-09_session9_strategy_research.md. Changing NOISE parameters = unverified → re-run noise_area.py.
- D89–D91 (user 2026-11-11): Lucid OFFICIAL payout consistency (Pro FUNDED only: largest day / cycle profit ≤ 40%, 35% for accounts bought/reset ≤ 2025-11-28 15:00 ET, unknown date → 35% + VERIFY; payout eligibility, not a breach; numbers in the Pro yaml `funded.payout_consistency`); NOISE fixed-size trades skip the TP-reward fit and are flattened live at the consistency day stop (N6). Telegram removed (Discord stays). BigBeluga MSO OFF by default (`indicators.mso.enabled`): gates G4–G6 + MSO score parts hidden, score renormalised; LunqFX without MSO = SHADOW only (enforced).
- D92 (user 2026-11-11; REMOVED by D174): Strategy button "NOISE + AI Duo — 50/50 risk split", default OFF (`strategy.noise_ai_split`, share 0.5 in the plan file): with NOISE and AI Duo both on, each side trades half size (round down, min 1 micro) and may use half the DLL (`risk/split_risk.py`, `SPLIT_BUDGET_EXCEEDED`); tighten-only; ~~AI Duo stays paper-only~~ (superseded by D102, user instruction: no strategy is forced paper-only; live gates unchanged); hedge lock applies. NOISE alone stays the main strategy.
- D137 (user 2026-11-13): toggle `strategy.eod_closed_balance` (default OFF): ON = on EOD-drawdown accounts the kill switch / MLL
  watchdog uses the CLOSED balance only (risk/eod_balance.py); intraday accounts unchanged; VERIFY with Lucid. Eval pass/bust shown in the UI
  come ONLY from config/eval_odds.yaml (session-21 realistic sim: kill switch, room check, brake, D57 shrink) — never hard-code figures.
- D138 (user 2026-11-13, lucidtrading.com Pro plan cards): Pro EVAL consistency 40% (no One Day Pass: D187, CONFIRMED); Pro 25K eval DLL $600;
  LucidScale DLL above initial trail = 60% of peak EOD profit (risk/lucid_scale.py via state.dll_for; CONFIRMED D189); Pro funded payout
  3 profitable days per cycle (D189: implied by 40% consistency, no separate Lucid minimum). Consistency day stop 38% of target on ALL plans (`internal.consistency_day_stop_buffer_pct: 2`).
  backend/scripts/make_plans.py uses a stale template: never regenerate the plan YAMLs, edit them in place.
- D142 (user 2026-11-14): Strategy button "JJ F.P.T STRAT" (`strategy.jj_fpt`, default OFF) = JJ's Fair Pricing Theory from his
  transcripts ONLY (docs/JJ_FPT_RULES.md; engine/jj_fpt.py, strategy_service.run_jj_fpt; controller sizes 25% of drawdown, one free
  account per trade, funded BOS only). Never mix rules from other strategies into it; change a rule only from the transcripts.
- D143 (user 2026-11-16): JJ F.P.T STRAT Lucid Pro fit (sizing only): per-trade risk = min(25% MLL, DLL left×0.9/3, MLL room/3,
  max_trade_risk_usd, consistency day stop/3) via engine/jj_fpt.trade_risk_usd; numbers in lucid_pro_*.yaml `jj_fpt_cfg`; table in docs/JJ_FPT_RULES.md.
- D144 (user 2026-11-16): Strategy button "GALA PRICE ACTION" (`strategy.gala_pa`, default OFF) = docs/GALA_RULES.md ONLY (engine/gala_pa.py,
  strategy_service.run_gala_pa; D143-style Lucid fit via engine/lucid_fit.py, divisor 3 = E2; single 2R bracket, trim/stop-move not built).
- D146: Strategy button "CONTI ORB" (`strategy.conti_orb`, default OFF) = docs/CONTI_RULES.md B only (engine/conti_orb.py; Lucid fit divisor 1).
- D147: Strategy button "CONTI VWAP" (`strategy.conti_vwap`, default OFF) = docs/CONTI_RULES.md C only (engine/conti_vwap.py; 25 pt emergency stop = gap).
- D145: Strategy button "OKALA 8020" (`strategy.okala_8020`, default OFF) = docs/OKALA_8020_RULES.md only (engine/okala_8020.py; 3-min entry bars because 200 s is impossible; add-to-winners exception, see non-negotiable 7).
- D148: Strategy button "BRUNI STRUCTURE" (`strategy.bruni_structure`, default OFF) = docs/BRUNI_RULES.md only (engine/bruni_structure.py; entry trigger = flagged gap; overlays risk/bruni_overlays.py OFF, tighten-only; no Kelly, no VAM).
- D149: Strategy button "CANDACE ICT SCALP" (`strategy.candace_ict`, default OFF) = docs/CANDACE_ICT_RULES.md only (engine/candace_ict.py; grades shrink size only; London off).
- D150: Order Flow option "ORDER FLOW · AUCTION (IMRE)" (`strategy.order_flow_cfg.auction.enabled`, default OFF) = docs/IMRE_AMT_RULES.md only (engine/auction_imre.py; estimated delta, no DOM).
- D151: TradingAgents ADVISOR before the D142-D150 strategies (`strategy.advisor.mode` OFF | ADVISORY default | GATE; bias/advisor.py + strategy_service.advise; GATE skips ADVISOR_DISAGREE only on a PROVEN ledger; NO_CALL never blocks; tighten-only).
- D152: GALA D4/D5 built: 2+ micros → ceil(n/2) off at 2R, runner stop to each closed 5-min candle's open until above entry (engine/gala_pa._follow_runner → StrategyOutput.stop_moves → Controller.strategy_stop_move → OrderManager.runner_stop, only after leg A filled); 1 micro = all at 2R; `trim_at_target` ON, `runner_trail_after_entry` OFF [GAP], runner target 4R [GAP].
- D153 (user 2026-11-20): GALA window_end 12:30 (was 10:35): the only later end that raised profit in IS and J (docs/results/new_strategies/gala_trade_more). USER RULE: never implement a change that cuts measured profit (e.g. NOISE gap-day skip, −19 %, not built); Lucid rules always on.
- User prefs (2026-11-22, overrides the 2026-11-10 agent line): new subagents on Sonnet at low effort (user, latest); save tokens/usage in every way; keep all info already given (record decisions in DECISIONS.md / HANDOFF.md).
- D158 (user 2026-11-22): Pro EVAL consistency CONFIRMED 40 % (50 % option unverified); card shows optional DLL removal and On-Demand payouts — modelled as study variants.
- D155 (user 2026-11-22): Pro eval consistency 40 % or the 50 % option → set eval.consistency_max_day_pct 50 (editable) → day stop 48 %.
- D156 (user 2026-11-22): toggle `strategy.fast_pass_150k` (default OFF) = EVAL 150K only: NOISE 4 @ $100 stop, CANDACE 3, both 2 at cushion ≤ $1,500 (risk/fast_pass.py; numbers in lucid_pro_150k.yaml `fast_pass_150k_cfg`, other plans inert); all checks still shrink/skip.
- D157 (user 2026-11-22): fast-pass switches per plan `strategy.fast_pass_25k|100k|150k` (default OFF, EVAL + own size only; one FastPassCfg, yaml `fast_pass_*_cfg`): 150K NOISE 5 @ $100 + CANDACE 4 (both 2 at cushion ≤ $1,500; supersedes D156 4/3), 25K N1 @ $75 + C2 (→1 < $333), 100K N2 @ $250 (→1) + C3 (→2) < $1,000; all checks still shrink/skip.
- D160 (user 2026-11-22): Order Flow card option `strategy.order_flow_cfg.ar_side_by_side` (default OFF, UNVERIFIED): AR Model signals run beside NOISE on a DIFFERENT free account (D144 one_account_per_trade; never the same account, opposite side stays HEDGE_LOCK, rule 7 unchanged); size = min(own, Lucid fit, half the NOISE fast-pass size) (risk/fast_pass.ar_side_cap); TradingAgents pre-session runs `strategy.advisor.pre_session_runs_min [240,60,30]` (bias/ar_pre_session.py, audit AR_BIAS_RUN, NO_CALL without key, advisory unless ledger proven); delta ESTIMATED.
- D161 (user 2026-11-22): only the 100K fast pass changed (faster per passfloor/RESULTS.md): NOISE 2 @ $250 (1 < $750), CANDACE 4 (1 < $1,500); `FastPassCfg.noise_steps|candace_steps` = per-strategy brake step lists (smallest applicable wins, strict < unless brake_inclusive; old fields convert). 150K and 25K stay D157 (replacements not faster). Rule: add nothing that cannot beat the previous pass speed.
- D162 (user 2026-11-22): fast pass rows from pass70/RESULTS.md (only what beats the built speed, floors kept): 150K N5@$100 (2 < $2,250, 1 < $1,500; grow +1 micro per $500 cushion beyond the first, max 6) + C5 (4 < $2,700, 1 < $1,500) + day lock 0.7; 100K N3@$100 (2 < $1,000) + C3 (2 < $600) + day lock 0.5; NEW `strategy.fast_pass_50k` N2@$75 (1 < $667) + C4 (3 < $1,000) + day lock 0.5 + NOISE lock 80 pt (per account via `FastPassCfg.noise_lock_trigger_pts`); 25K unchanged. New FastPassCfg fields noise_grow_per/noise_max_contracts/day_lock_pct (NOISE only, reuses EVAL_DAY_LOCK) — only ever shrink/skip, EVAL + own size only.
- D163 (user 2026-11-22): 150K fast pass CANDACE grows +1 micro per $1,500 cushion beyond the first, max 6 (`FastPassCfg.candace_grow_per|candace_max_contracts`, default inert; steps still cap it); 50K fast pass day_lock_pct 0.5 → 0.4. Source docs/results/pass_fastest/final_search/RESULTS.md; only shrink/skip.
- D164 (user 2026-11-23): Strategy page fast-pass cards show weekly profit targets (needed = eval target / (median days / 5); simulated avg = 5-year profit / 260) per account + a calculator (0-20 accounts per plan, default 1, remembered in localStorage); figures ONLY from config/eval_odds.yaml `fast_pass_weekly` (api/dashboard._fast_pass_weekly); 50K/150K flagged NOT RE-MEASURED after D163.
- D184 (user 2026-11-25): the D165 MGC button is now the add-on "Also trade MGC", NOT a one-at-a-time choice (runs beside MAIN; docs/DECISIONS.md D184).
- D165 (user 2026-11-23): Strategy button "NOISE + CANDACE · MGC" (`strategy.mgc_noise_candace`, default OFF, UNVERIFIED "30-day yfinance test only"; docs/results/yf30/RESULTS.md) = same NOISE + CANDACE engines on MGC (`mgc_noise_candace_cfg` in the Pro yamls, modes MGC_NOISE / MGC_CANDACE, fixed 1 micro, METALS group, own market switch, checks only shrink/skip). 30-day Yahoo continuous data (not MGC.v.0) cannot prove an edge: never present it as verified.
- D166 (user 2026-11-23): option `strategy.fast_pass_late_day` (default OFF, UNVERIFIED held-out PF 1.12) INSIDE the fast-pass cards = late-day momentum 3rd edge on MNQ (engine/late_day.py, strategy_service.run_late_day; 15:00 entry with the 09:30-13:30 trend, 60 pt stop, flat 15:59). Only with that plan's fast pass ON, EVAL, own size; sizes in `fast_pass_*_cfg.late_contracts|late_steps` (25K inert); checks only shrink/skip; docs/results/new_edge/late_leg_sizes/RESULTS.md.
- D167 (user 2026-11-24): one strategy button ON at a time (backend 422, UI turns others off; main NOISE+CANDACE = one choice; fast-pass plans independent, all 4 cards shown); page order main → Order Flow (secondary) → closed Lesser dropdown. docs/DECISIONS.md D167.
- D168 (user 2026-11-24): per-account rule plans: `accounts.plan` (NULL = inferred from size, else active plan; Accounts page dropdown); `RulesHolder.rules_for(account)` / `account_error(account)` feed every per-account rule lookup (MLL, DLL, target, consistency, payouts, fast pass, Lucid fit, kill switch); hedge lock/automation/news/strategy buttons stay household-wide; missing/invalid plan = block that account's new entries + banner + log (never fall back); Risk page edits the ACTIVE plan only. Details docs/DECISIONS.md D168.
- D154 (user 2026-11-20): CANDACE keep_all_sweeps ON — every sweep followed on its own (engine/candace_ict._advance); max 1 position, same-bar tie → higher grade then earlier sweep; OFF = D149 exactly. User chose the 5-year view (310 trades +$1,844 vs 100 +$755 at 1 micro) over the held-out rule for this change.
- D174 (user 2026-11-24): removed superseded NOISE variants: D92 NOISE+AI Duo split button/code and preset `pro25k_classic`; old saved keys ignored on load; `side_budget_left` check kept dormant for safety. docs/results/agent_review_2026-11-24/legacy_noise_removal.md.
- D175 (user 2026-11-24): MAIN and Order Flow are mutually exclusive on every path (save 422, load/rollback `enforce_one_choice`, option toggles); the ONLY way both run is the option "MAIN FAST PASS + ORDER FLOW (separate accounts)" (default OFF, needs 2+ eligible accounts, D160 `ar_side_by_side`, all Lucid rules and hedge lock unchanged). Size card shows the fast-pass sizes read from the plan yamls (EVAL only; Regular/High risk = fallback). "Iceberg proxy" (ATR zones) is OFF for now, cannot be turned on.
- D176 (user 2026-11-24): TradingAgents is advice only, never a gate, for every strategy (supersedes the D151 GATE part and the D49 G2 bias gate part; D77/D74 AI block/sizing removed): runs 05:30 / 08:30 / 09:00 ET, failure = NO_CALL advice, never a block. D177 OPEN: fast pass on FUNDED/LIVE NOT built (user rules decision pending); fast pass stays EVAL only.
- D178 (user 2026-11-24): the public HTTPS URL / Cloudflare tunnel connection is OPTIONAL (note, not counted in the "ready" line; supersedes that line of D93); no server gate changed, all other mandatory connections and live gates unchanged.
- D179 (user 2026-11-24): early-close days from config/early_closes.yaml (UNVERIFIED, editable): no new entries from close-45 min, flatten at close-20 min (EARLY_CLOSE); late-day skipped; missing date = nothing changes; closes D173.
- D180: Fast Pass sizes for FUNDED / LIVE exist behind two separate switches (typed phrases, default OFF, UNVERIFIED; LIVE only while all live gates pass); all funded / live guards still apply; Evaluation Mode stays EVAL only (supersedes D177).
- D182: household = max 5 active funded (all funded plan types combined) + 5 live (config/household.yaml, CONFIRMED Lucid help center 2026-11-24), 6th refused; on-demand payouts (LucidPro, DLL ON, from this session's profit, trading paused until end of day, Hedging Violation = ineligible) are PLANNED by the app, never submitted; payout_pending(now) blocks the account for the rest of the session after any request; calculator default payout = every session at the close (r9 study: on-demand pays ~65% less).
- D183: Strategy page no longer shows the Evaluation-Mode size and Afternoon-fade-during-evaluations cards (user 2026-11-25); settings kept at their current stored values, not editable in the UI.
- D194 (user 2026-12-04): AnkhReflect = our own clean-room CrossTrade replacement (no CrossTrade code). NinjaTrader 8 add-on on the user's PC connects OUT to `/api/ankh/ws` (pairing secret ≥ 32 chars); `execution/adapters/ankhreflect.py` keeps the CrossTrade adapter contract + error rules; exactly ONE bridge saved (both → none attached + banner); counts as broker_connected only while the add-on is connected; PAPER until A3 (C# add-on) + A4 (Sim tests on the user's PC) pass. docs/ANKHREFLECT_SPEC.md.
- D195 (user 2026-12-04): AnkhReflect option hidden behind a developer password (Connections → Developer options; argon2 hash only in api/dev.py, never the plaintext; 5 tries / 5 min; audited; one-click lock; the lock never cuts an already saved bridge).
