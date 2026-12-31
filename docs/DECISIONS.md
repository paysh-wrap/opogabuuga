# Decisions log (user-approved changes to Master Prompt v9.2)

## D1 — 2026-11-05 — Instruments added
- MGC (Micro Gold, COMEX): tick 0.10, tick_value $1.00, fee_rt VERIFY, enabled: false until §16.6 gate passes.
- MYM (Micro Dow / "US30"): tick 1.0, tick_value $0.50, fee_rt VERIFY, enabled: false until §16.6 gate passes.
- Lucid availability: both listed on Lucid's "Approved Products and Commissions" support article
  (per search results; the article host is blocked in this build session — confirm in your dashboard).
- Fees updated from Lucid's list: MNQ/MES/MYM $0.50/side → fee_rt 1.00; MGC $0.80/side → fee_rt 1.60 (VERIFY).
  The spec's §21 unit cases keep using the $1.50 placeholder as explicit test inputs.
- Correlation: MYM ∈ {YM,MYM} ⊂ EQUITY_INDEX (hedge lock applies with MNQ/MES).
  MGC ∈ {GC,MGC} ⊂ new METALS super-group (own hedge lock; not locked against equity index).
- Max 1 open position per account still applies across all instruments.
- min_stop_ticks / stop_buffer_ticks / slippage become per-instrument (global default + override).
- Bias proxies: YM→DIA, GC→GLD (TradingAgents).

## D2 — 2026-11-05 — Morning window 06:45–11:30 ET (was 09:35–11:30)
- windows: [["06:45","11:30"],["13:30","15:30"]] (still a user setting, editable in Risk UI).
- Schedule moved so everything is ready before 06:45:
  calendar 06:00 → bias 06:10 (10-min timeout) → pre-flight 06:40.
- Pre-09:30 is Globex overnight: thinner liquidity, 08:30 ET news (blackouts still apply).
  Backtest data must include overnight bars; report results per window slice.

## D3 — 2026-11-05 — API Keys page (UI + API)
- Page "API Keys" (under Connections): TradingAgents (repo URL, pinned version/tag, LLM provider + key,
  data vendor key), historical data key (e.g. Databento), broker/relay, notification webhooks.
- Keys write-only: encrypted at rest (OS keychain/Fernet), never returned by the API (last 4 only),
  never logged; "Test" button per key; audit-logged changes.
- TradingAgents key added later by user; until then bias = NO_TRADE + alert (spec §15) — so
  trading stays blocked by G2 unless user enables a documented bias-OFF ablation for PAPER only.

## D4 — 2026-11-05 — Dedicated Automation page
- New UI page "Automation" (not only a panel on Trade): master mode OFF/SEMI/FULL, per-account arm +
  overrides, pre-flight result, attestation, auto-pause reasons + resume rules, kill switch, approval queue,
  live rule-check table per account (DLL left, MLL distance, consistency headroom, hedge lock, news/flat times).
- Built in Phase 5 (controller) + Phase 6 (UI). Every Lucid rule check runs in pure risk code before any
  order; any error blocks new entries (§1.9).

## D5 — 2026-11-05 — Dashboard login
- Admin login created via `make create-admin` (Argon2 hash in DB only; plaintext never stored or committed).
- Username: PayDay (user request, 2026-11-05). Existing installs: `python -m app.cli rename-user admin PayDay`.

## D6 — 2026-11-05 — TradingAgents install
- Pinned tag v0.7.1 (commit 3e44faafa042daf953f6ec2422ae36bb1fd4f50f), Apache-2.0.
- Installed by `make tradingagents` into its own venv (.venv-ta); trading process talks to it via a
  JSON subprocess runner with a hard timeout. REVIEW / unknown rating → NO_TRADE + alert.

## D7 — 2026-11-05 — "1:1 mode" toggle (APPROVED in part; build in Phases 3/4/6)
User request: Risk Management toggle enabling 1:1 reward:risk trades; ONLY in that mode up to 3 losses/day
(normal mode keeps 2); in that mode take 50% profit at 75% of the distance to take-profit.
This overrides the §7 2–3R pillar while ON (user-owned change; the Lab may never toggle or tune it).
Unchanged in this mode: all gates, DLL/MLL pre-trade checks, kill switch, consistency guard, hedge lock,
news/flat times, force_floor after a loss, Evaluation Mode scope.
Answers (user, 2026-11-05): TP exactly 1R. Up to 3 losses/day in this mode. Up to 5 trades/day when on a
3-trade winning streak, never exceeding the 40% consistency rule.
Interpretation (confirm): trades 4 and 5 are allowed only while the CURRENT consecutive-win streak today is >= 3
(W W W → 4th ok; W W W W → 5th ok; W W W L → stop). Config: one_to_one_mode.*
DLL note: per-trade DLL check is never weakened, so on large risk bases (> ~$2,085 at default tiers) a 3rd loss
cannot fit the $600 DLL and the day ends after 2. EVAL (max base $1,437.50): 3 losses = $450.98 incl. margins ✓;
Evaluation Mode: $506.53 ✓; FUNDED at $3,000 cushion: $810.72 ✗ → 3rd trade skipped by the DLL check.
Answers 2 (user, 2026-11-05): stop → breakeven after the 75% partial. One contract: trail the stop into profit,
~25–35% of the way (config: lock 0.30R at the 75% trigger, bounds 0.25–0.35R, ratchet only). A loss on the 4th
trade ends the day. Must pass its own backtest gate (≥100 trades, E ≥ 0.20R net, PF ≥ 1.4, 0 violations) before
paid accounts. Stages: EVAL + FUNDED (LIVE pending). Handles EOD and intraday drawdown accounts.
Still open: Q7 apply the 40% consistency cap on FUNDED too (firm has none there)? LIVE stage allowed?

## D8 — 2026-11-05 — Minimum hold time (Lucid microscalping rule)
- Lucid (FAQ, per search results): flagged if > 50% of profits come from trades held <= 5 s. VERIFY.
- Parameters: behavior.min_hold_seconds 6, firm_microscalp_hold_seconds 5, rapid_trade_warn_pct 20,
  firm_microscalp_pct 50 (config-validated: hold > 5 s, warn < firm limit).
- Enforcement (Phase 4/5): every app-initiated exit waits until held >= 6 s. Never delayed: stop-loss,
  broker TP leg, kill switch, MLL/DLL breach, news flatten, flat times (earlier rules win, per user).
- Metric: % of profit from trades held <= 5 s, per account per payout cycle; warn at 20%.
- Proposal (needs approval): pause NEW entries on an account if that share reaches 35%.

## D9 — 2026-11-05 — Funded drawdown type default = EOD
- User: Lucid account stages are usually EOD drawdown → funded.drawdown_type: eod (VERIFY).
  (A third-party guide said LucidDaily funded is intraday — confirm in your dashboard.)
- Both types stay fully supported: each account has its own drawdown_type (Accounts page) and the MLL
  tracker / guard / 1:1 management follow the account's type. Spec §21 MLL tests for both types are kept.

## D10 — 2026-11-05 — Exclude 09:30–09:35 (opening bell)
- Windows: 06:45–09:30, 09:35–11:30, 13:30–15:30 ET.
- Backtest (Phase 8) reports performance with vs without 09:30–09:35; if excluding it hurts, the Lab raises a
  suggestion for the user (windows are a user setting, never changed automatically).

## D11 — 2026-11-05 — Indicator source access
- Official pages: LunqFX https://www.tradingview.com/script/HGW9NYJZ-ICT-Fractal-Model-HTF-Candles-CISD-C2-Targets-LunqFX/
  (open-source per search results); BigBeluga https://www.tradingview.com/script/mFMTYEYR-Market-Structure-Oscillator-BigBeluga/
- tradingview.com is blocked by this build environment's network policy; user cannot paste source.
- Phase 2 builds Paytience's OWN implementation of the spec's definitions (§5–§6) in Python + Pine (no copied code).
  It is labelled "spec-derived, not yet verified against the original source". Verification: (1) read original
  source once tradingview.com is allowed and align semantics; (2) §5.2 three-way parity over ≥20 sessions —
  mismatch blocks LIVE and Lab promotions (unchanged).

## D12 — 2026-11-05 — Alert id carries the direction (spec §5.3 bug fix)
- §5.3's id = ticker-profile-time-event. Two same-type events in opposite directions on one bar (outside bar
  sweeping both sides, CISD both ways, divergence both ways) would share an id and the second would be dropped as a
  duplicate. Id is now ticker-profile-time-event-DIRECTION (Python + Pine + tests). No trading rule changes.

## D13 — 2026-11-05 — Order route research (decision needed before Phase 5)
- TradersPost lists Lucid Trading as a supported prop firm (automation + copy trading allowed); Lucid permits bots
  (HFT banned). Native Tradovate API keys are generally not issued for prop accounts (third-party reports).
- TradersPost sends orders but (to my knowledge) does not report positions/fills back → kill switch, reconcile and
  stop-modify confirmation would run in CONSERVATIVE MODE (§4) and FULL-AUTO would stay blocked (§1.9).
- Options for read-back: (a) ask Lucid support whether Tradovate API/OAuth can be enabled on your account IDs;
  (b) CrossTrade + NinjaTrader (reads positions/P&L; needs NinjaTrader running on a Windows PC).

## D14 — 2026-11-05 — Heartbeat carries the structure snapshot
- §5.3 heartbeat had price only, so oscillator strength (score item) would go stale between structure events.
  HEARTBEAT now also carries `mso` {trend, osc, htf_trend} (optional field; backward compatible). Bridge + Python.

## D15 — 2026-11-05 — Phase 3 interpretations (confirm or correct)
- Cooldown streak resets when a model reaches T1 (or T2) — "a TP between failures resets the streak" (§21).
  Cooldown is per symbol+profile and lasts the rest of the trigger session + 5 more trading sessions.
- Gate failures are HARD (skip now: bias against/none, C1 too small, cooldown, model failed/traded/C3 closed,
  T1 traded through, instrument disabled) or TRANSIENT (wait for the next bar: window, news, feed, calendar,
  structure, divergence, R:R at this price, score). A waiting model EXPIRES after 6 bars or half of C3.
- Entry price = the close of the bar whose HEARTBEAT has arrived; events for a bar wait for that bar's close.
- "Not halted" (G1) has no separate data source; a halt shows up as a stale feed, which blocks entries.
- Paytience_Bridge_Strategy.pine (§5.5, Strategy Tester) is built after Phase 4, once risk + guard exist.

## D16 — 2026-11-05 — Approvals: 1:1 on LIVE, funded consistency, win-rate filters, self-learning
- 1:1 mode stages: EVAL, FUNDED, LIVE.
- 40% consistency also on FUNDED (user's own limit): cap = 40% × max($1,250, payout-cycle profit so far),
  day stop at 35% of the same reference (interpretation — confirm). Built in Phase 4 (risk/consistency.py).
- Win-rate filters E1–E7 active in 1:1 mode (stricter-only; config one_to_one_mode.filters); E2/E6 need ≥ 30
  recorded samples or the 1:1 trade is skipped (fail-closed). E8 = Lab slice suggestion (Phase 9).
- Self-learning A1–A8 approved. Built now: A4 (regime/time-slice tags on every signal), A5 (disabled instruments
  evaluated in SHADOW, never traded). Scheduled: A1/A2/A8 Phase 8 (backtest), A3/A6/A7 Phase 9 (Lab).
- Fix found while building: bias lookup ignored the proxy ETF (gold would have used the Nasdaq bias); bias is now
  read per instrument proxy (QQQ/SPY/DIA/GLD).

## D17 — 2026-11-05 — Phase 4 interpretations (confirm or correct)
- DLL remaining = DLL + min(0, today's P&L incl. open): profits today do not add room (conservative).
- Worst-case check: contracts × (stop + fees + slippage) + $40 margin ≤ min(DLL remaining, MLL distance − $100 kill
  distance), so the kill switch never has to fire because of a planned stop.
- Funded consistency (D16): cap 40% / day stop 35% of max($1,250, payout-cycle profit so far).
- 1:1 partial on an odd contract count closes ceil(n/2) (same split as the drawdown guard's leg A).
- Effective rules = YAML ⊕ Firm Rules versions ⊕ My Settings versions; if a stored version stops validating, the
  app reports it and must not trade (Phase 5 automation checks `rules.error`).

## D18 — 2026-11-05 — DLL room measured from today's best P&L (safe under every reading)
- Sources disagree whether Lucid's $600 DLL is measured from the prior close (fixed floor) or trails today's high.
  Room = DLL − (today's best P&L incl. open − current P&L). Profits never add room; giving profit back uses room.
  Stricter than or equal to both readings (user: "whatever best protects the account").
- D17 item 2 confirmed by user: worst case must fit both the DLL room and the kill-switch distance.

## D19 — 2026-11-05 — Conflicts to verify with Lucid (docs/LUCID_SUPPORT_MESSAGE.md)
- Tradovate's own help center: prop/evaluation accounts are NOT eligible for Tradovate API keys → the native
  Tradovate route is very likely unavailable; read-back must come via a supported bridge (CrossTrade/NinjaTrader)
  or stay in conservative mode with SEMI-AUTO.
- A third-party guide says every LucidDaily FUNDED account uses intraday drawdown regardless of purchase choice —
  this conflicts with D9 (funded default EOD). Per-account drawdown type handles both; confirm with Lucid.

## D20 — 2026-11-05 — Lucid rules checked on Lucid's own help center (docs/LUCID_RULES.md)
- Funded drawdown is ALWAYS intraday → funded.drawdown_type back to intraday (replaces D9's EOD default).
  Drawdown guard therefore turns ON for funded accounts until the MLL locks at $25,100 (§8, as designed).
- Fees, DLL $600, MLL/lock, contracts, microscalping, news, payouts, live: all match config.
- DLL is fixed per session (does not trail). D18's stricter "from today's best P&L" stays (user: protect the account).
- Automation explicitly permitted.

## D21 — 2026-11-05 — Indicators verified against the original sources
- BigBeluga MSO: ROC/stdev → sigmoid → EMA(10); 5/5 pivots; ChoCh = first break in a direction; divergence on
  oscillator pivots (5/5). LunqFX: one model at a time; HTF candle closes on the next period's first bar; CISD not
  reset by deeper sweeps; failure beyond the sweep even after T1; raw midpoint T1; pre-tick = C2 close beyond T1.
- Python + Pine bridge rewritten to match; LIVE still gated on ≥ 20-session three-way parity.

## D22 — Evaluation Mode one-button toggle (user request, 2026-11-05)
Typed phrase replaced in the UI by one ON/OFF button + a confirm dialog. Backend still requires the phrase (UI sends it
after confirm). Still EVAL-only, capped $140, all other rules unchanged.

## D23 — 1:1 option inside Evaluation Mode (user request, 2026-11-05)
`eval_mode.one_to_one`: when ON, EVAL accounts with Evaluation Mode effective use 1:1 plans (TP 1R, 0.75R partial → BE,
3 losses/day, all D7 rules). Never FUNDED/LIVE via this option. 1:1 backtest gate still applies before LIVE use.

## D24 — Per-account EOD / Intraday trailing toggle (user request, 2026-11-05)
Automation page → each account: "EOD trailing" | "Intraday trailing". Must mirror the account at Lucid (it drives MLL
tracking and the drawdown guard). Any account may use either (user choice); when it differs from the stage default
(EVAL=EOD, FUNDED=intraday per D20) the account shows a ⚠ "confirm in your Lucid dashboard" note. Change refused while a
trade is open.
New accounts default to the stage's drawdown type from the rules file (was always EOD — fixed for FUNDED).

## D25 — Lucid sim → live path (user, 2026-11-05)
EVAL and FUNDED accounts are Lucid SIMULATED accounts (real orders to Lucid's Tradovate sim via CrossTrade);
LIVE = real money after Lucid moves you (≥ 1 processed payout; $6,000 day trigger). Badges: APP PAPER (our simulator),
LUCID SIM, LUCID LIVE $. Payout line counts processed payouts toward live (`funded.payouts_to_live`, VERIFY — user to
confirm the number). Once any account is LIVE, sim accounts are blocked (§10, account_selector). Live rules from config
(start $0, EOD, no DLL, $15k sim-profit cap) — all VERIFY.
D25 update (user-confirmed): 1 processed payout qualifies for live (Lucid risk team decides); 5th payout enters the
live review pool (not required). Config: funded.payouts_to_live 1, funded.payouts_live_review 5.

## D26 — Phase 7: payouts + economic calendar (2026-11-05)
- Payouts: pure `phases/payout_plan.py` (sweep above $28,100 / skim half of week profit when locked; ≥ $500; never
  below $26,100 buffer; ≥ $1 profit since last payout). Weekly Fri 17:05 ET in-process scheduler. Lucid has no API:
  app plans + reminds; user marks "I requested it" (account stops trading) → "Paid" (paper balance debited).
- Calendar: Finnhub's economic calendar is PREMIUM ("Premium Access Required", verified) → using the free
  ForexFactory weekly JSON (nfs.faireconomy.media, format verified: ISO dates with ET offset; impact High/Medium/
  Low/Holiday). USD + High only. Refreshed every 4 h; cached in DB. Covers the current week only: a date outside the
  fetched week = no data = no trading (§15). Feed terms could not be read (Cloudflare) — personal, low-rate use.

## D27 — Phase 8: daily TradingAgents bias job (2026-11-05)
06:10 ET Mon–Fri: TauricResearch/TradingAgents v0.7.1 runs once per enabled instrument's proxy ETF (QQQ for MNQ) in
its isolated venv. Rating → five-tier map. Missing key / failure / timeout / unknown → NO_TRADE + alert (that
instrument doesn't trade). Failures can be retried ("Run now" on Today); a valid bias is never re-run that session.

## D28 — Review fixes (2026-11-05)
- News flatten was missing: now on every heartbeat, open trades are flattened `news_flatten_before_min` (2) /
  firm `news_breach_min_before` (1) before a USD high-impact event; hard-breach stages (FUNDED/LIVE, and EVAL since
  LucidDaily disallows news) stay flat until `news_breach_min_after` (1) after. Tested.
- Simulator fills from on_bar were also left queued (harmless, but could be applied twice): now delivered once.
- EOD MLL update was never scheduled (EOD accounts' MLL would never trail up → app under-estimated risk): now runs
  weekdays at `schedule.eod_update` 16:50 ET (after the 16:44 hard flat) on the settled balance, once per session.

## D29 — Phase 9: backtest + Monte Carlo (2026-11-05)
- Replay uses the live code end to end: 1-min CSV → Python ports of LunqFX fractal + BigBeluga MSO (TIGHT 1m→15m,
  STD 5m→60m) → bridge alerts → real webhook → gates → risk → order manager → simulator (fees, slippage, stop-first),
  in a throwaway app + DB. EOD MLL update per session. ~7 s per day of 1-min data.
- Inputs history can't give are explicit assumptions on the result: bias (recorded TradingAgents decisions only →
  missing days = no trade; or a fixed bias), no historical news calendar.
- Stats: win rate, net, avg R, PF, max DD, best-day share vs 40% consistency. Monte Carlo resamples whole days with
  EOD trailing $1,000 drawdown → eval pass/fail rate + median days.
- Data: CSV upload (Databento GLBX.MDP3 ohlcv-1m or any 1-min OHLC with UTC/epoch time). Databento API pull not
  built (needs your key + verified API format).

## D30 — Focus on LucidPro / LucidFlex; gold (2026-11-05)
- 8 plan rule files from Lucid's help center; plan picker on Risk page (switch only when flat); default Flex 25K.
- Schema: optional eval consistency / DLL, funded news allowed, Flex funded scaling (firm max micros by settled
  profit), payout caps (Pro per payout #, Flex 50% of profit + 5 profitable days), Flex MLL lock on payout request,
  max 5 payouts. Pro 25K–150K per-trade risk capped so two max losses fit the DLL (§11 test).
- Markets buttons (Gold MGC / Nasdaq MNQ / US30 MYM / S&P MES); micro contracts only. Backtest per market with an
  edge breakdown (hour ET, weekday, direction, profile, exit). A gold research agent is gathering MGC specifics.

## D31 — Hold time + half-off defence (user, 2026-11-05)
- Lucid has no minimum-minutes rule; only microscalping (> 50% of profit from trades held ≤ 5 s = flagged). App exits
  wait ≥ 6 s; Dashboard shows each account's % of profit from ≤ 5 s trades (gold at 20%).
- Half-off defence (internal.adverse_half_enabled, default ON; adverse_half_at 0.85–0.95, default 0.90): when every
  confirmation is against the trade (MSO trend flipped AND an MSO CHoCH against since entry) and price has gone 90% of
  the way to the stop, close one of two equal brackets (≈ half), once per trade, after the 6 s hold. Needs ≥ 2
  contracts (trades of 2+ are placed as two identical brackets). The stop on the rest is unchanged.
  Live via CrossTrade: closing a single bracket isn't built yet (API not verified) → reported, nothing sent.
- Note: spec early exits (C3 close / CHoCH against before +1R → full exit) exist in code but were never wired.
  Left unwired pending your choice (full exit vs this half-off rule).

## D32 — Lucid rules: never broken (user, 2026-11-05)
Enforced: flat 16:40/16:44 (Lucid 16:45); EOD/intraday MLL + kill switch; DLL; consistency (plan-specific); max
contracts + Flex scaling; microscalp (≥ 6 s app exits, ≤ 5 s profit share tracked); no hedging (hedge lock, 1
position per account); news per plan; payouts per plan rules. Added now: household limits for real accounts (10 total,
5 funded, 5 live — 11404617) and inactivity warning (Lucid deletes after 30 days with no $1 P&L — 11404632).
Only intraday trading (scalps + day trades, flat before the close); nothing overnight.

## D33 — Cooldown counts only qualified models (user-approved, 2026-11-05)
Gold backtest (Oct 2026, 741 models): 592 skipped by COOLDOWN because failures of models the strategy would never
trade kept re-arming it. Now a MODEL_FAILED counts toward the 3-failure / 5-session cooldown only if that model's
signal passed every gate. T1/T2 hits still reset the streak.
Also fixed: backtests were rate-limited by the live webhook limiter (≈ 90% of replayed alerts dropped).

## D34 — Real futures contracts; morning jobs before gold's London window (user, 2026-11-05)
- Orders name the actual futures contract Lucid/Tradovate trades (MGCZ6, MNQZ6), never the continuous chart symbol
  (MGC1!). app/contracts.py picks the front month from config `instruments.*.contract`: metals roll 2 business days
  before first notice day (GJMQVZ), equity index 8 days before the 3rd-Friday expiry (HMUZ). `override` pins a contract
  (exchange holidays aren't modelled). No contract config → order refused. Dashboard market buttons show the contract.
  TradingView signals still come from MGC1!/MNQ1!.
- Backtests label their data source; spot data (e.g. XAUUSD) is flagged "NOT FUTURES — signal counts only".
  Real MGC/MNQ futures data to be loaded once the app is near finished.
- Calendar 02:30, bias 02:40, pre-flight 02:50 ET (were 06:00/06:10/06:40) so gold's 03:00 window is tradeable live
  (before: no bias until 06:10 → live couldn't trade what the backtest did).
- Approved safety fixes from the review: feed-independent watchdog (flat/news/MLL), 16:44 hard flat enforced with
  retries, flatten exits book real fill P&L, failed emergency flatten stays tracked + retried.
- $50–70k/year analysis dropped for now (user).

## D35 — More signals on MGC/MNQ (user, 2026-11-05)
- R:R minimum 1.75 (was 2.0), all plans. User: "I'll settle with 1.75". Target: MGC 2–4 signals/day, MGC+MNQ 3–5 trades/day.
- New strategy switches (defaults = old behaviour; set per plan once proven on futures data):
  filters.require_mso_agree / require_structure_break (G4/G5 hard vs score-only), filters.t1_through_ok_with_limit,
  score.exclude_unknown (neutral bias / unproven T2 rate leave the max instead of scoring 0), profiles.enabled
  (["STD"] = intraday 5m→1H only).
- Fixed: entry.mode limit_cisd now sends LIMIT brackets (before: market orders → every fill failed the R:R recheck),
  unfilled limits cancel after limit_timeout_bars and don't count as trades. Live partial-leg cancel not supported by
  CrossTrade (account pauses) — VERIFY before live.
- Futures test (Yahoo MGC=F/MNQ=F 1m, 18 sessions, neutral bias): as built 0 trades. Best so far "c4" (1.75R, limit
  CISD, G4/G5 score-only, exclude_unknown, neutral min 60, C1 ≥ 0.4 ATR, T1-through OK with limit, MGC 03:00–15:30,
  MNQ 06:45–15:30, max 5/day): MGC 19 trades (~1/day) 42% win, PF 1.43; MNQ 10 trades, 10% win (TIGHT 1m stops in
  2–8 min). STD-only: ~0.2/day. Half of MGC passes don't fill (limit timeout). Sample far too small → need longer
  futures history before setting any of these live.
- UI modes requested by user: Scalping, Intraday, Low risk, 1:1.

## D36 — Blend for MGC + MNQ, Lucid Pro/Flex (user, 2026-11-05)
- Pro/Flex plans (not the legacy Daily file the test suite uses): rr_min 1.0 (targets 1R–3R), limit_cisd entry, G4/G5
  score-only, T1-through OK with limit, neutral score 60 + exclude_unknown, C1 ≥ 0.4 ATR, MGC enabled 03:00–15:30 ET,
  MNQ 06:45–09:30 + 09:35–15:30, max 5 trades/day; 1:1/scalp max 5 (7 on a win streak); low risk max 7/day.
- Lower risk: if half risk can't buy 1 micro, trade 1 micro when it costs ≤ normal-mode risk (never more).
- Fixed: signal-history cache aged in wall time → backtests never "proved" T1 rates (scalp/1:1 always skipped).
- UI: Trading mode selector (Intraday default / Scalp / 1:1) + Lower risk; Connections: Fincept + OpenBB (info only,
  never touches TradingAgents bias, gates or sizing).
- Futures backtest (Oct 12–Nov 5, 18 sessions, neutral bias, Flex = Pro 25K): normal MGC 40 trades 48% PF 1.28,
  MNQ 19 trades 32% PF 1.41 (~3.3/day). Low risk: MGC 42 (48%, PF 1.48), MNQ 24 (38%, PF 1.58) ≈ 3.7/day.
  Scalp: real T1 hit rate < 55% → its 65% filter blocks almost all (needs a design decision).
- make_plans.py still uses the Daily file as its template: re-running it would drop D36 from Pro/Flex. Don't
  regenerate without porting D36.
- Win rate (D36b): setups without a CHoCH/BoS after the sweep keep trading but target 1R (filters.no_break_rr_cap
  1.0); with a structure break they keep 1R–3R. Futures 18 sessions: MGC 61% win PF 1.73 +$601 MC 95%; MNQ 43% win
  PF 1.73 +$404 MC 92%; ~3.6 trades/day total. One parameter, same effect on both markets, but small sample —
  re-check on longer data.

## D37 — H1 best-hours filter, normal Intraday mode only (user-approved 2026-11-06)
- Instruments get `intraday_windows`; used ONLY when low risk, 1:1 and scalp are all OFF (pure `apply_intraday_windows`).
- MGC 05–07, 09–12, 13–15:30 ET; MNQ 08–09:30, 09:35–10, 11–12, 14–15 ET. Low risk / 1:1 / scalp keep full windows
  so their trade counts are unchanged.
- Sample (Pro 25K, 18 futures sessions, neutral): MGC 61%→71% win, PF 1.73→3.92; MNQ 43%→67%, PF 1.73→4.66;
  ~2 trades/day in Intraday. Hours chosen in-sample (1–6 trades/hour) — confirm on longer data (Databento).

## D38 — Scalp + 1:1 trade again, same signals as normal (user-approved 2026-11-06)
- 1:1 filters E1–E6 off in Pro/Flex plans (min_samples 0 = off; min_score = normal 60); E7 news kept.
- Fix: a stop move that races a same-bar TP/stop fill is not a broker failure (stop no longer WORKING) — real
  modify failures still flatten + pause (§8). This was pausing 1:1 accounts after ~2 trades.
- User: model-fail cooldown does not apply in Scalp mode (`filters.model_fail_cooldown.in_scalp: false`).
- Pro 25K, 18 sessions, neutral: 1:1 MGC 40 tr 65% PF1.56, MNQ 24 tr 50% PF2.06; Scalp MGC 22 tr 50% PF0.66
  (−$86), MNQ 16 tr 56% PF5.75. ~Half of placed limit orders don't fill (all modes).

## D39 — fills/stops use only the finest live price feed (from session 4's "D37" WIP, merged + tested)
- Controller.bar_feed_ok: 5-minute bars are ignored for fills/stops/management while 1-minute bars arrive (within
  3 of their bars); falls back to the slower feed if the finer one goes silent. Half-off defence reads the trade's
  own profile MSO. Test fixed (it checked after the 1-minute feed had gone silent).

## D40 — §17 self-improvement loop (Lab), built 2026-11-06 (user: "strategy must constantly self-improve")
- lab/tunables.py: TUNABLE_PARAMS = only §17.2 keys with bounds; steps ≤ max_param_step_pct (25%) of the range;
  everything else rejected (pillars, firm rules, risk %, Eval Mode, cooldown, lock-in, payouts, windows, R:R).
- lab/challenger.py + lab/cycle.py: weekly (schedule.lab_cycle) and on demand ("Run Lab now"): recorded sessions →
  walk-forward (older 75% train / newest 25% test) → champion vs one-step neighbours → best train candidate that
  keeps WIN RATE and ≥90% of the TRADE COUNT (user rule) → must beat the champion out of sample by
  self_improvement.min_improvement_r with ≥ min_oos_trades → pending Proposal (plain-English explanation).
- Approved proposals apply at the next 18:00 reset as a versioned "lab" settings layer (re-validated); one-click
  rollback; max one per cooldown_days. Nightly session backtest (existing) keeps feeding the Lab page.
- Not built yet: SHADOW run of a challenger before proposal (§17.3), automatic rollback on live rolling-30 E
  (§17.4), Optuna search (one-step neighbours used instead), bootstrap CI guard.
- D40b (same day): SHADOW + AUTO-ROLLBACK built — the loop now closes by itself:
  nightly (every session) → backtest recorded bars + shadow_check (challenger vs champion on sessions recorded
  since it was found; pass needs ≥ shadow_min_sessions 10 and ≥ shadow_min_trades 20, same-or-better win rate,
  ≥90% trades, E ≥ champion; fail after shadow_max_sessions 30) → pending (or auto-approved when
  self_improvement.auto_promote_paper and the app is PAPER) → 18:00 apply → nightly auto_rollback when the live
  rolling-30 net-R E since the change < the champion's out-of-sample E recorded when it was found.
  Still not built: Optuna search, bootstrap CI guard.

## D42 — MNQ off (user, 2026-11-06)
- All Pro/Flex plans: `instruments.MNQ.enabled: false` (every mode: Intraday, Low risk, Scalp, 1:1). MGC only.
- Why: MNQ not profitable after the D39 realistic-fill fix (22 Yahoo sessions) and MNQ Scalp lost in every period of
  35 months of Databento data (Results K). Re-enable from the Risk page market toggle or the plan file once proven.
- Legacy lucid_daily_25k.yaml (test fixture) unchanged.

## D43 — Scalp and 1:1 strategies retired (user, 2026-11-06)
- User: "only keep what was profitable … get rid of scalping strategy and 1:1". After D39 (realistic fills) both lost
  on MGC (1:1 PF 0.61, Scalp PF 0.45) and MNQ Scalp lost in every period of 35 months (Results K).
- Kept: Intraday (best hours, MGC) + the Lower-risk sizing toggle.
- risk/low_risk.retire_short_modes forces one_to_one_mode / scalp_mode / eval_mode.one_to_one OFF in the rules holder,
  whatever a plan file or an older stored setting says. The keys are no longer editable in My Settings; the Risk page
  mode cards, the "How Scalp and 1:1 exit" panel, the Eval-Mode 1:1 checkbox and the Backtest mode picker are gone.
- The dormant engine code (1:1 plan builder, scalp runner) stays for now so old trades/replays still read; it can be
  deleted in a later clean-up.

## D44 — Trend-side filters (built, all OFF until proven) — 2026-11-06
- Research Results L: on MGC setups at a fixed 1.75R target, trading only on the trend side roughly doubled the win
  rate (VWAP, EMA 200 5m, UT Bot 5m). Samples too small (7–15 trades) → built as switches, default OFF.
- indicators/trend.py (pure, Decimal, incremental, closed bars only): session VWAP (resets 18:00 ET), EMA 200 on
  5-minute bars, UT Bot (key 1, ATR 10; QuantNomad's open-source formula) on 5-minute bars. Fed from the heartbeat
  bars TradingView already sends (1m bars are bucketed into 5m) → no Pine/TradingView change.
- Engine gate TREND (only when a switch is on): wrong side → WAIT "TREND_AGAINST"; not warmed up → WAIT "TREND_WARMUP".
  Every signal records features.trend for research. Plans: filters.trend {vwap, ema200_5m, utbot_5m}: false;
  editable in My Settings.

## D45 — Squeeze Momentum switch (built, OFF) — 2026-11-06
- Results N (4 months real MGC, fixed 1.75R): Squeeze Momentum [LazyBear] rising in the trade direction on BOTH 5m
  and 15m: 43% / 54% win, +0.07R / +0.46R (45 trades) vs no filter 26% / 27% (−0.3R). Best of ~1,800 pairs → must be
  confirmed on the 7-year MGC.v.0 data before use.
- indicators/trend.py: _Squeeze (Decimal; momentum = linreg(close − avg(avg(hh20, ll20), sma20), 20, 0)), 15m bucket;
  direction()["squeeze_5m_15m"] = +1/−1 when 5m and 15m agree, 0 = disagree/flat (blocks), None = warming up.
  Switch filters.trend.squeeze_5m_15m (plans: false; My Settings; Risk page checkbox). Unit test vs an independent
  float reference on a random walk + gate test. Full test suite NOT yet re-run after this change (next session).

## D46 — Per-account automation override (master prompt §13 / line 267: "only more restrictive") — 2026-11-06
- Accounts page → Mode: inherit (global) | SEMI (approve each) | OFF (no automation). Never looser than the global mode
  (FULL is not an option; the API refuses it).
- OFF: automation and approvals never place trades on that account. SEMI: never auto-executed; in global FULL the
  other accounts still auto-execute and an approval is queued for the SEMI account(s) only.
- The manual ticket is the user's own explicit order for one account, so the override does not block it (all risk
  checks still apply). Code: automation/controller.py override_allows (unit-tested truth table) + 2 flow tests.

## D47 — Main strategy = trend-aligned 1.75R (user, 2026-11-06: "find the best intraday strategy … 1.75 R:R … still
## save it as the main strategy — TradingAgents (the main component) is not connected yet")
- Search: 7 years of real MGC (Databento MGC.v.0, May 2019 – Oct 2026), 5,768 filled setups, fixed 1.75R target,
  ≤3-filter combinations (indicators, score, C1/ATR, T2 R:R, stop size, structure, hours, side, weekday): picked on
  2019–2023 ONLY, judged on unseen 2024–2026 (docs/results/tools/best175.py, Results P).
- No combination reaches 50% on the unseen years; 70% at 1.75R is not reachable with these setups. Even a PERFECT
  daily bias (hindsight) lifts the chosen strategy only 41% → 49%.
- Previous plan (D36 1R/2–3R mix + D37 best hours) re-measured with the engine on Nov 2024 – Oct 2026: 391 trades,
  43% win, PF 0.87, −$1,201 (the 58% came from 22 sessions and did not hold).
- New main (all Pro/Flex plans): trade_plan rr_min 1.75 / rr_max 1.8 (1.8 so tick rounding never drops a target
  under 1.75R), filters.no_break_rr_cap null (no 1R targets), filters.trend utbot_5m + ema200_5m ON (trade only when
  both agree with the direction), MGC intraday_windows removed (D37 hours hurt on unseen years: 38% → 30%), MGC
  window 03:00–15:30 ET. Unchanged: every gate, score ≥ 60, C1 ≥ 0.4 ATR, risk tiers, Lucid rules, TradingAgents G2.
- Offline at 1.75R: 2019–2023 60 tr 43% −0.01R · 2024–2026 44 tr 39% −0.01R (≈ break-even before bias).
- ENGINE, Nov 2024 – Oct 2026 (not used to choose): 65 tr, 40% win, PF 1.34, +$594, +0.13R/trade (old plan −$1,201).
- Revert: git revert of the D47 commit (or switch the two trend filters off + rr 1.0/3.0 + no_break_rr_cap 1.0).

## D48 — Lock: no plan may aim below 1.75R (user: "why did it take 1R trades when it was supposed to be 1.75–3R")
- Root cause (Results Q): D36 lowered rr_min 1.75 → 1.0 in Pro/Flex 37 minutes after D35; D36b capped no-break
  setups at 1R. 84% of the old plan's trades aimed below 1.75R.
- app/config.py now refuses rr_min < 1.75 at load time; tests/unit/test_plans.py checks every shipped plan.
  Changing this needs an explicit user decision AND a code change — it can't happen through a plan file again.

## D49 — Main strategy = trend-aligned 1.5–2.5R on MGC + MNQ + MES (user 2026-11-06: "it can even be as low as 1.5
## — do 1.5–2.5"; "profit first + test MNQ/MES with the same rules, add a market only if profitable")
- All Pro/Flex plans: trade_plan rr_min 1.5 / rr_max 2.5 (target = min(T2, 2.5R), skip if T2 < 1.5R), no 1R targets,
  UT Bot 5m + EMA200 5m must agree (unchanged from D47). MNQ re-enabled (supersedes D42) and MES enabled (supersedes
  the D1 gate) — both with full windows 06:45–09:30 + 09:35–15:30 ET; D37 best hours removed everywhere. MGC 03:00–15:30.
- Config floor (D48) lowered to 1.5 at the user's request: no plan below 1.5R can load.
- Engine, same rules, NEUTRAL bias, Nov 2024 – Aug 2025 (first 10 months; full 2-year runs → Results R):
  MGC 33 tr 36% +$142 (D47 same months: 24 tr +$83) · MNQ 25 tr 44% +$696 · MES 14 tr 36% +$140 ·
  combined 72 tr 39% PF 1.45 +$978, ≈0.33 trades/day (2–4/day is NOT reachable profitably with these setups).
- TradingAgents (G2): ~85% of these trades already go with the day's direction (trend filters see it intraday); a
  55–60%-accurate daily bias adds ~+1–2 pts win rate but halves the trades and lowers profit. Option for the user
  (not applied): block only on strong ratings (BUY/SELL), map OVERWEIGHT/UNDERWEIGHT to NEUTRAL.
- MNQ + MES share the EQUITY_INDEX hedge lock (never opposite directions household-wide); 1 position per account.

## D50 — MGC + MNQ only, max 3 trades/day, TradingAgents blocks only on strong calls (user 2026-11-06)
- User: "MGC & MNQ", "at least 2 trades a day, maximum three", "Yes apply it" (bias), "only regular Pro and Flex".
- All Pro/Flex plans: MES off again; internal.max_trades_per_day 3 and low_risk_max_trades_per_day 3; bias.rating_map
  BUY → LONG_ONLY, SELL → SHORT_ONLY, OVERWEIGHT/HOLD/UNDERWEIGHT → NEUTRAL (both sides; neutral score ≥ 60).
  Plan picker/API offer only lucid_pro_* / lucid_flex_* (legacy Daily file kept for the test suite only).
- Strategy unchanged from D49 (1.5–2.5R, UT Bot 5m + EMA200 5m). Highest R:R: offline on 7 years MGC the result per
  trade is flat from 1.5R to 3R (1.5–3.0 marginally best, −0.01R offline ≈ +0.1R engine); above 3R too few setups.
- Trades/day reality (engine, Nov 2025 – Feb 2026, max 3/day): EVERY setup = MGC 0.80 + MNQ 0.72 ≈ 1.5/day,
  ≈ break-even (MGC −$215, MNQ +$210); D49-filtered 0.23/day and −$386 in this weak stretch. 2–3 profitable trades/day
  is not available from this setup type. Lucid audit (sub-agent): no rule broken; Flex DLL null and Pro DLL $600 are
  VERIFY — confirm with Lucid.

## D51 — MES eliminated; Lower risk mode 7 trades/day (user 2026-11-06: "Eliminate MES", "for low risk mode do 7")
- MES removed from every Pro/Flex plan (instrument, ES correlation group entry, SMT pair). Legacy Daily file (tests only)
  untouched. Normal mode max 3/day; Lower risk mode = its own limit, 7/day (risk/low_risk.py now uses
  max(normal, low_risk_max_trades_per_day) instead of min(2×normal, cap)).

## D52 — Final: MNQ takes every setup, MGC keeps the D49 trend filter (session 8 end)
- 1-year engine run, Nov 2025 – Oct 2026, Pro 25K rules, rr 1.5–2.5, max 3/day, NEUTRAL bias (data/{mgc1y,mnq1y}):
  MNQ every setup 169 tr 0.64/day 36% PF 1.12 +$562 · MNQ UT+EMA200 28 tr 46% PF 1.49 +$373 · MNQ structure break
  40 tr 45% PF 1.72 +$762 · MGC every setup 215 tr 30% −$870 · MGC UT+EMA200 27 tr 19% −$367 · both, every setup
  384 tr 1.46/day −$308. MGC was positive with D47/D49 on Nov 2024 – Oct 2025.
- New per-market switch instruments.<SYM>.trend_filters (default true). Pro/Flex: MNQ false (every setup), MGC true.
- The user's original spec (MNQ, 9:35–11:30 + 13:30–15:30, hard G4/G5, 2–3R, neutral score 75): 8 months → 9 trades
  (~1/month), 44% win, +$316 — profitable but almost never trades.
- 3+ profitable trades/day per account is not available from this setup type on MGC + MNQ (all setups = 1.46/day).

## D53 — TradingAgents + Vibe-Trading + OpenBB blended into the daily bias (user 2026-11-07)
- Vibe-Trading (HKUDS/Vibe-Trading, MIT, PyPI vibe-trading-ai 0.1.19 pinned) installed in its own venv `.venv-vt`
  (make vibetrading / start.py), run as a subprocess only. Connections card "Vibe-Trading": provider Claude
  (anthropic, LANGCHAIN_TEMPERATURE=1 for current Claude models) / Qwen (DashScope intl) / OpenRouter / OpenAI + key +
  optional model; Save & Test checks install + key. Runtime files in data/vibe-trading.
- Blend (app/bias/vibe_trading.blend, pure + tested): TradingAgents is the backbone (no rating = NO_TRADE). After it
  rates GLD/QQQ, Vibe-Trading gets OpenBB daily context (last, change %, 20-day average, 10 closes) and answers
  LONG/SHORT/NEUTRAL + confidence. If TradingAgents limits the day to one side and Vibe-Trading says the opposite with
  confidence ≥ 60 → NEUTRAL (both sides; intraday rules decide). It never blocks a side, sizes or places trades.
  Stored on the decision (raw "BUY·VT SHORT 85", reasoning + [Blend] note) and shown wherever the bias is shown.
- Why "can only unblock": on the final plan's real trades (last year) a daily direction barely matters for MNQ
  (perfect hindsight: with-the-day 35% vs against 36%); for MGC it matters (39% vs 14%). A wrong daily call that blocks
  a side costs more than a right one gains unless accuracy is very high; a 20-day-trend rule (OpenBB) flipped sign
  between the two years tested → not used as a hard rule.

## D54 — MNQ trades from 03:00 ET (user: "at least 1-2 trades a day", profitable)
1 year engine (Nov 2025–Oct 2026): MNQ 06:45 start 169 tr 0.64/day +$562 · 03:00 start 248 tr 0.94/day 35% PF 1.07
+$492 · 03:00 + 8-bar limit timeout 289 tr 1.09/day +$408 (not applied: global setting, untested on MGC).
With MGC (47 tr, +$215) ≈ 1.1 trades/day combined, profitable. AI-tool estimate (D53 model on these trades):
win rate +0 to +1 pt at 55–65% accuracy; Vibe-Trading blend recovers ~10 trades/$40 vs TradingAgents alone.

## D55 — Strategy buttons: NOISE (verified) on, LunqFX + Opening-drive as buttons, MGC off, AI advisory ledger (user 2026-11-09)
- User (session 9): "do 1-4 and yes keep old strategy as a button and also … Opening-drive pullback, MNQ as a button
  too"; "add win rates/passing rates next to the buttons"; focus Lucid Pro 25K; "maximum trades … that don't break" it.
- Research: docs/results/2026-11-09_session9_strategy_research.md (7 agents, Databento 2019–2026, pick 2019–2023 /
  judge 2024–2026). Only the noise-area intraday momentum on MNQ passed: hourly checks + 1% emergency stop →
  held-out 440 trades, 45.0% win, +$25.81/trade, PF 1.33; Pro 25K sim 57% pass / 42% bust at 1 micro.
- `strategy:` section (config.StrategyCfg; My Settings keys strategy.lunqfx / strategy.noise / strategy.open_drive,
  versioned + rollback). Pro/Flex plans: noise ON, lunqfx OFF (its setups run in SHADOW, skip reason STRATEGY_OFF),
  open_drive OFF. Legacy Daily file unchanged (LunqFX only).
- NOISE: app/engine/noise.py (pure) + app/signals/strategy_service.py (from TradingView 1-minute heartbeat bars —
  non-negotiable #1 kept). Live engine reproduces the research exactly (parity test + full 2019–2026 replay:
  440 tr / 45.0% / PF 1.33). Warm-up: 10 stored RTH sessions. G1-style gate (window, calendar, news) per entry.
- Pillar changes approved by the user for these strategies only: §7 R:R window (NOISE exits by band/VWAP trail with a
  1% emergency stop + 10% safety TP; OPEN_DRIVE R:R ≈ 0.95), §6 confluence (signals not from LunqFX/MSO), §9 sizing
  (fixed 1 micro: no score tiers, no per-trade $ cap; the worst case at the emergency stop must still fit the DLL left
  and the MLL distance − kill distance — risk/checks.TradeLimits.fixed_contracts, 100% covered). Drawdown Guard and
  half-off defence do not apply to strategy trades. Exits are app-initiated (minimum hold D8 respected, retried).
- OPEN_DRIVE (not verified: in-sample PF 1.00) trades paper (is_sim) accounts only (PAPER_ONLY_STRATEGY).
- MGC disabled in every Pro/Flex plan (every gold strategy failed). MES stays out (it lowered Pro 25K results).
- AI bias (app/bias/ledger.py + policy.py): every daily call scored against the session's real RTH move from stored
  bars; ADVISORY until ≥ 30 scored calls with Wilson lower bound ≥ 70% (NOISE break-even) and Brier < 0.25; only then
  may a strongly-agreed call block the opposite NOISE side (BIAS_PROVEN_AGAINST). LunqFX G2 unchanged.
- UI: Strategy page → strategy buttons with tested win rate, Pro 25K pass/bust, PF, $/trade, trades/week, NOISE
  warm-up progress, AI ledger badge. Numbers are static research facts (app/engine/strategy_catalog.py).

## D56 (user 2026-11-09, session 10): AI-only strategy button — PAPER ONLY, default OFF
- `strategy.ai_bias` (Strategy page). Trades MNQ only when TradingAgents AND Vibe-Trading agree strongly on the day's side
  (bias/policy.combine agree_strong, ≈ 27% of days): entry at the 09:31 bar close, 0.5% broker stop, 10% safety TP,
  flat 16:00, 1 micro (AiBiasCfg). Paper (is_sim) accounts only (PAPER_ONLY_STRATEGY).
- Not back-testable (spec §15: no LLM runs on past dates / hindsight leakage). The card shows "—" for win/PF/$ and a
  hindsight 1-year ceiling by assumed accuracy (docs/results/session10/README.md §3: 100% +$267/tr … 50% +$8/tr).
  Real evidence = the calibration ledger.

## D57 (user 2026-11-09, session 10): drawdown-scaled emergency stop for NOISE / AI_BIAS instead of the $500 pause
- User: "lower risk as account goes into drawdown or whatever it takes to take more trades". Pure risk/checks.pretrade:
  fixed-size NOISE/AI_BIAS skip the pause floor; if the worst case at the plan's stop > strategy.drawdown_shrink (0.6) ×
  room (min(DLL left, equity − MLL − kill distance)), the stop is tightened to fit; tighter than
  strategy.drawdown_min_stop_pct (0.2%) → DRAWDOWN_TOO_DEEP. Kill switch, DLL, MLL, one-position, hedge lock unchanged.
  OPEN_DRIVE and LunqFX keep the pause floor. Set strategy.drawdown_shrink = null to restore the old pause.
- Evidence (README §7): app e2e Jul–Aug 2026 got worse (−$795 vs −$539: tightened stops hit). User reviewed and chose
  to keep it as is (2026-11-09). Also kept: NOISE 1% stop ($250 / $80–120 fixed stops tested on 1 year, §8–9: not
  better for the Pro 25K pass rate).

## D58 (user 2026-11-09, session 10): NOISE fixed $250 emergency stop + afternoon fade = MAIN strategy button
- NOISE emergency stop = fixed $250 per contract (noise_cfg.emergency_stop_usd, 124 pts on MNQ: (250 − $1 fee − 2 ticks
  slippage) / $2); null → the old 1% stop. Parity with the research script tested for both. 5 years: PF 1.36, no losing
  year, worst trade −$250. Grid caveat: NOISE $250 is a narrow peak (±$50 → ≈ 60% pass) — watch it live.
- PM_FADE (engine/pm_fade.py pure, strategy_service.run_pm_fade): 13:01–15:29 ET, close beyond VWAP ± 2.0 × population sd
  of (close − VWAP) today → fade at market, target = VWAP, fixed $250 stop, flat 15:55, 1 per day, only when NOISE has
  no PASS signal today; a too-near target (< 4 ticks) ends the day (TARGET_TOO_CLOSE), like research. PAPER accounts only.
  Live difference to research: research skips days NOISE trades at ANY time; live can only know "no NOISE trade yet"
  (a later NOISE signal is then blocked by the one-position rule while the fade is open).
- Strategy page: MAIN card first ("NOISE + Afternoon fade"), ON switches strategy.pm_fade + strategy.noise; ON in all
  Pro/Flex plans. Research: NOISE $250 + fade $250, 5 years 1 micro: +$25,345, PF 1.33, Pro 25K pass 66% / bust 32%.

## D59 (user 2026-11-09): projected weekly income on the Dashboard
- GET /api/income/projection?plan=&accounts=1–5&micros=1–5&cadence=5|10 (plan whitelisted to config/rules/lucid_*.yaml).
  Pure app/backtest/income_projection.py replays the MAIN strategy's 5-year research trades
  (app/backtest/data/main_strategy_5y.csv, shipped as package data) through the plan's own funded rules (MLL + lock, soft
  DLL, buffer, min request, cycle profit, caps, 40% consistency, max payouts, split; Flex 50% / profitable days / MLL lock).
  Dashboard card "Projected weekly income": per week, per payout, year average / median / middle half, max possible,
  ≥1-payout %, bust %, wait for the 1st payout, with plan / accounts / micros / weekly-or-2-weeks selectors.
  Labelled as a research projection (same trades on all accounts, no open-trade drawdown / news, no eval fees).

## D60 (user 2026-11-09): account growth in the income projection
- income_projection.size_for: base micros, +1 per `grow` $ of cushion above the trailing MLL beyond the first `grow`,
  max 5, shrinks again with the cushion; applied at the start of each session. Eval replay eval_path (plan's eval
  target / MLL / lock / soft DLL / consistency / profitable days). Dashboard card: "Account growth" selector.
  Projection only — the live sizing for NOISE / PM_FADE stays fixed (strategy.*_cfg.contracts) until the user decides.

## D62 (user 2026-11-09): Pro 150K sized at 3 micros for NOISE + afternoon fade
- lucid_pro_150k.yaml strategy.noise_cfg.contracts = 3, pm_fade_cfg.contracts = 3 ($250 stop is per contract → $750
  worst case per trade, 17% of the $4,500 MLL). Other plans stay 1 micro until the user picks their size.

## D62b (user 2026-11-09): Pro 150K = 6 micros, Pro 100K = 4 micros (replaces D62's 3 micros on 150K)
- User's explicit sizing. 5-year research at these sizes: eval 54% pass / 46% bust on both; 5 funded accounts: 150K
  $827 per 2 wk (median year $13,500, bust 54%), 100K $692 (median $9,228, bust 55%); worst trade = 33% of the MLL.
  Research-best alternatives shown to the user: 150K 4 micros + brake (cushion < 50% → 2): $952 / $23,706 / bust 27%;
  150K 3 micros; 100K 2 micros. Change back in config/rules/lucid_pro_{100k,150k}.yaml (strategy.*_cfg.contracts).

## D63 (2026-11-09): automatic size per account (replaces D62/D62b plan-wide micros)
- User: "set the different risk automatically for the different account sizes". Asked which table → no preference →
  research-best table (docs/results/session10/README.md §21–22), in every Pro/Flex plan under strategy.size_table:
  25K → 1 micro · 50K → 2 (cushion < 50% of MLL → 1) · 100K → 2 (< 30% → 1) · 150K → 4 (< 50% → 2).
- Pure app/risk/strategy_sizing.py (100% covered): tier = largest row ≤ the account's own size (Account.starting_balance,
  plan account_size when unknown); brake when cushion (equity − current MLL) < brake_below × the row's MLL. Applied to
  NOISE and PM_FADE in the controller before the pre-trade checks (which still cap at firm/internal max and check the
  worst case vs DLL / MLL room); audited as trade.auto_size. Other strategies keep their fixed contracts.
- Dashboard income card: "Micros each" defaults to "Auto (by account size)" and shows the chosen size + brake.
- Caveat: the app loads ONE plan for all accounts (MLL/DLL/payout rules). Accounts of different sizes are sized
  correctly, but their firm rules come from the loaded plan — select the plan that matches the accounts.

## D64 (user 2026-11-09): Regular / High-risk size profiles, drawdown brake LIVE
- Strategy page: two buttons (versioned My Settings strategy.high_risk). Regular = strategy.size_table: 25K 1 · 50K 2
  (< 50% → 1) · 100K 2 (< 30% → 1) · 150K 3 (< 50% → 2). High risk = strategy.size_table_high: 25K 1 · 50K 2 (< 50% → 1)
  · 100K 3 (< 50% → 1) · 150K 4 (< 50% → 2). Brake in both, applied live by risk/strategy_sizing (D63); audit
  trade.auto_size carries the profile. NOISE trailing exit and $250-per-micro stop unchanged. Dashboard income card:
  "Size profile" selector (active / Regular / High risk). Numbers: docs/results/session10/README.md §24.

## D65 (user 2026-11-09): Lucid Pro payouts — largest allowed, every 2–3 days
- Confirmed from Lucid's help page (user screenshots): no payout window, request any day once eligible; per cycle:
  profit ≥ $250/$500/$750/$1,000, largest day ≤ 40% of the cycle, balance stays ≥ buffer (MLL + $100), min $500.
- payouts.mode "max_eligible" (pure phases/payout_plan): balance − buffer, capped (1st / next), consistency per cycle;
  payouts.frequency "every_n_sessions": daily check at session_check_time (17:05 ET), ≥ min_sessions_between (2)
  sessions after the last processed payout, one open payout at a time. All Pro plans set to this (user: "try to get a
  payout every 2–3 days"). Option payouts.min_pct_of_cap (Payouts page "Wait for ≥ 50% of the cap") — agent study:
  most take-home on 100K / 150K Regular (150K: $1,003 per 2 wk vs $881 every 10 sessions, same bust); 25K / 50K /
  150K High do best with slower requests (every 10 / every 5). Lucid has no API: the app plans + notifies, the user
  requests in Lucid's dashboard; trading blocks while a submitted payout is pending (trade as if already deducted).

## D66 (user 2026-11-09): Evaluation Mode revised for the MAIN strategy (EVAL stage only)
- strategy.size_table_eval (Pro plans; Flex evals not studied → none): used for NOISE / PM_FADE when Evaluation Mode
  is effective for the account (risk/eval_mode.eval_mode_effective: EVAL stage only — non-negotiable 10).
  25K 1 · 50K 2 (< 50% → 1) — unchanged, every faster setting lost value · 100K 2 growing +1 per $1,200 cushion to 4
  (brake < 30% → 1) + day lock-in (stop for the day once today's profit ≥ 33% of the remaining target,
  EVAL_DAY_LOCK) · 150K 4 (brake < 50% → 2). Agent study (eval_speed_report.md): median sessions to pass 100K
  102 → 88, 150K 103 → 84, pass % 65 → 68 / 67 → 68, value per eval 105% / 102%. Original LunqFX keeps 10/12/14% tiers.

## D67 (user 2026-11-09): Pro payouts = maximum allowed, every 2 weeks
- User overrode the 2–3 day setting: lucid_pro_*.yaml payouts.min_sessions_between = 10 (10 trading days after the last
  processed payout), mode max_eligible, min_pct_of_cap null. Payouts page: "Days between payouts" select (10 / 5 / 3 / 2).
  Strategy, sizing, brake, stops, Evaluation Mode and the 40% consistency rule are untouched (payout planning only).
  Study numbers at this cadence (5 funded accts, per 2 wk · bust): 25K $317 · 57%, 50K $564 · 44%, 100K $643 · 26%,
  150K Regular $881 · 24%, 150K High $952 · 27%.

## D68 (user 2026-11-09): payout cadence per Pro size — 25K / 50K every 10 trading days, 100K / 150K every 5
- lucid_pro_100k / 150k payouts.min_sessions_between = 5 (weekly); 25K / 50K stay 10. Study (payout_timing_report.md,
  5 funded accts, per 2 wk · bust): 100K $643 · 26.0% → $702 · 27.5%; 150K Regular $881 · 23.5% → $954 · 24.5%; 150K High
  $952 · 26.8% → $1,064 · 27.9%. 25K / 50K every 5 would add ~9% income but +5–6 pts bust → kept at 10.

## D69 (user 2026-11-09): Pro 25K High-risk evaluation (sprint then protect) + fix of D66 growth
- strategy.size_table_eval_high (Pro plans): 25K evals trade 4 micros per signal and 1 micro once < 50% of the
  $1,250 target remains (taper_below_remaining 0.5 → taper_contracts 1; pure risk/strategy_sizing); 50K/100K/150K rows
  = the D66 eval rows. Used when Evaluation Mode is on (EVAL stage only) AND the High-risk button is on. Funded 25K stays
  1 micro (2 micros funded: bust 64–73%, income −25–35%). Agent study (eval25k_report.md, 593 starts, 120 sessions):
  1 micro 63% pass / 34% bust / median 36 sessions → B2 52% / 48% / 7 sessions; value per eval −17%.
  Best variant (30-min NOISE checks + 5 entries + opening-drive as eval-only extras: 58% / 42%, median 7, value −9%)
  NOT built: needs per-stage signals and opening-drive on EVAL accounts (D55: paper only) — needs user approval.
- BUG FIXED: the D66 controller built SizeTier without grow_per / max_contracts, so 100K eval growth was ignored.
  Test now asserts the growth reaches the sizing (test_eval_growth_row_is_applied_by_the_controller).

## D70 (user 2026-11-09/10): Pro 25K High-risk eval = 3 micros × $150 stop ($450 total), taper to 1 micro (replaces D69's 4 × $250)
- strategy.size_table_eval_high 25K row: contracts 3, stop_usd 150 (new per-row emergency stop, applied by the controller
  before the pre-trade checks), taper to 1 micro once < 50% of the $1,250 target remains. Regular eval stays 1 micro × $250.
- Agent study under the LIVE safety rules (eval25k_total_risk_report.md): 3 × $150 taper: pass 31% / 0% bust / 69%
  frozen, median 8 sessions to pass, 42 to a first pass counting restarts, value per eval $514 — vs 1 micro × $250 55% /
  35 / 59 / $913. Win rate falls with tighter stops (50% → 46% at $150). Total worst case $350–$750 all tie (pass 31–37%);
  $1,000 (4 × $250) is clearly worse. Frozen = the D57 shrink + DRAWDOWN_TOO_DEEP skip after a stop-out (no bust, no trading).
- Open decision for the user: relax the freeze for EVAL accounts (study assumption: 3 × $150 → 49% pass / 51% bust).

## D71 (user 2026-11-10): freeze with $50 left to the loss limit instead of $100 (Pro plans)
- internal.kill_switch_mll_distance = 50 in lucid_pro_{25k,50k,100k,150k}.yaml (others keep 100). It is the margin used by the
  kill switch (flatten + pause when equity − MLL ≤ distance), the pre-trade "NEAR_MLL" check and the room for the
  worst-case check / D57 stop-tightening → fewer frozen accounts, more room per trade, thinner safety margin
  (a slippage gap > $50 could now breach the limit). Measured (kill_distance_report.md): pass +0–4 pts, bust 0%, income +$6–45, win rate unchanged;
  extra risk only under a +$100 stop-out slippage stress (0.5–6% bust). PM_FADE is not tightened by D57 (controller passes shrink only for NOISE/AI_BIAS).

## D72 (user 2026-11-10): AI bias joins the strategy when live evaluation trading starts — record first, then switch on
- User chose "record, then switch on": from the first live EVAL session the daily AI call (TradingAgents + Vibe-Trading) is
  stored and scored in the calibration ledger (bias/ledger.py). It may BLOCK a NOISE entry only once proven
  (≥ 30 scored calls, Wilson lower bound ≥ 70%, Brier < 0.25, both tools agree strongly) — already wired in
  signals/strategy_service.py (ledger.may_block). Until then ADVISORY; no filter, no sizing change.
- Open: (a) the user's TradingAgents/LLM key is not connected — no calls are recorded until it is; (b) PM_FADE is not
  gated by the ledger (a fade trades against the intraday move, so its required accuracy is unknown — needs a study
  before wiring); (c) TradingAgents self-learning loop / OpenBB input still not built.

## D73 (study 2026-11-10, awaiting user): PM_FADE under D57 stop-shrink — measured, NOT adopted
- User: "yes, especially if it helps". Measured (docs/results/session11/pm_fade_d57_study.md): covering PM_FADE lowers eval
  pass in 2021–23 on every plan (−4 to −8 pts on 50K+), no gain in 2024–26, funded income never higher, bust 0% both.
  Fails the held-out rule → controller.py keeps shrink for NOISE/AI_BIAS only; PM_FADE keeps the pause floor + $250 stop.

## D74 (user 2026-11-10): AI-bias SIZING "version B" on 100K/150K — built, gated by the live record
- Study: docs/results/session11/ai_bias_sizing_study.md (70 seeds/cell; bust 0% everywhere). B = agree +1 micro (cap = tier base + 1),
  disagree −1 (min 1), never blocks. Pays on 100K/150K at ≥ ~60% accuracy; loses on 25K at every accuracy; 2024–26 gains are 2–3× smaller.
- Code: strategy.ai_sizing (default on), ai_sizing_min_account 100000, ai_sizing_min_accuracy 0.60, ai_sizing_min_calls 60;
  risk/strategy_sizing.bias_size (pure), bias/ledger.sizing_call (0 until ≥ 60 scored calls with observed hit rate ≥ 60%, Brier < 0.25),
  wired in automation/controller.py after auto_contracts. Audit "trade.auto_size" logs ai_call + contracts_final.
  DLL / D57 / worst-case / firm-max checks still apply after it. 25K and 50K never change. No calls recorded yet (AI key not connected) → no effect today.
- Note: observed hit rate over 60 calls is noisy (a true 55% tool can pass ~25% of the time); the study shows a 55% tool roughly breaks even on 100K, so the downside is small.

## D75 (studies 2026-11-10, AWAITING USER — nothing built): final-push proposals
- P1 NOISE profit lock (+100 pt → stop to entry +10 pt; a locked stop-out ends NOISE for the day). P2 reset frozen evals at once
  (25K < $150, 100K < $300, 150K < $225). P3 25K High-risk recover mode. P4 cushion sizing on funded (fewer dead accounts, less income).
  Rejected: second market MES/MYM/M2K, 30-min NOISE checks, extra entries, looser D57. Numbers: docs/results/session11/README.md.

## D76 (study 2026-11-10): order blocks + SMT (MNQ vs MES) on NOISE / PM_FADE — built, shadow only, NOT enabled
- User asked for OB + SMT as FILTER and as OB STOP ANCHOR. Built pure indicators (order_block.py, smt.py), engine/structure_filter.py and
  strategy.structure_filters (enabled=false, shadow_log=true). Filter can only block; anchor only if tighter than the fixed stop and never applied live.
- Measured on 5y MNQ/MES (pick 2021-23, judge 2024-26; docs/results/session12/README.md): baseline 48.6% / $9,363 IS, 51.0% / $15,982 HO.
  No variant improved held-out win rate and profit meaningfully (best IS pick: HO win 50.7%, +$292 but win rate down); SMT cuts trades 17-84% and profit
  23-100%; OB anchors cut win rate 1-9 pts and profit 2-25%. Stays OFF. LunqFX results are in a separate report by another agent.
- LunqFX (study 2026-11-10, docs/results/session12/LUNQFX.md): engine PASS setups (shadow plans, lucid_pro_25k, 22 sampled months 2021-11..2026-10,
  R:R 1.75-3.0, 1 micro). Baseline IS 54.7% / -$11,555 (508), HO 53.9% / -$27,322 (675). In-sample pick OB filter (5m OB, body 1.0 ATR, block within
  60 pts of an opposing OB): IS 65.9% / +$4,736 (440), HO 62.9% / -$5,724 (603) — win rate and profit both better held-out, but still a loss.
  SMT hurts (HO win 43-50%, all worse). OB stop anchor: no effect (a tighter OB stop almost never keeps R:R <= 3.0). Wired as
  strategy.lunqfx_structure (enabled=false, anchor_stop=false, shadow_log=true; engine/lunq_structure.py, signals/service.py; tests). Recommendation:
  keep OFF — LunqFX stays a SHADOW strategy; the OB filter is the first candidate if LunqFX is ever revisited (needs the full 60-month run).

## D77 (study 2026-11-10): gate chain for NOISE + PM_FADE re-measured — no gate added, AI threshold made a config value
- Gates for these two strategies = G1 + (optional OB/SMT/MSO-divergence structure filter) + AI ledger + pillar risk (G8). G2/G3/G5/G7/score belong to LunqFX. Pillars/risk untouched.
- Measured on 5y MNQ (pick 2021-23, judge 2024-26; docs/results/session13/README.md): window/hour/cooldown/band re-tuning, Big Beluga MSO structure, MSO divergence, LunqFX
  fractal agreement: none improves held-out win rate AND profit (fractal/structure raise win rate only by cutting 35-55% of trades and most profit). All stay OFF.
- Finding: the earlier-fade gain is hindsight (the fade's NOISE-free-day set uses the whole day). Causal rule ("no NOISE signal yet") costs about 25% of profit and +10 pts bust
  vs the validated numbers; the app's projections are optimistic by that much (open: rebuild the stream causally).
- AI gate: ADVISORY by default; threshold now config `strategy.ai_gate_min_accuracy` (default 0.70, range 0.55-0.95). Simulated 55-70% accuracy: a light block (~5-12% of trades)
  moves held-out win rate by at most +0.5 pt with mixed profit/bust; heavy blocks cut trades 20-45% and profit. No real ledger data exists (AI key not connected).
- Built: `strategy.structure_filters.mso_div_filter` (OFF), `/api/strategies.gate_chain`, GateChain UI on the Strategy page.

## D78 (user 2026-11-10, session 13): AI ledger fast-track backfill + live-ledger fixes
- Backfill (Strategy page button, /api/ai-ledger/backfill): TradingAgents + Vibe-Trading run as-of each of the last N (default
  60) MNQ sessions through the existing subprocess runners; stored as proxy `QQQ.BF` / version `BACKFILL:`; shown only as
  "estimate (possible hindsight)"; NEVER counts toward the D55 live proof (all live readers filter on the plain proxy).
  Rate-limited, stops on 3 errors in a row with banner, cancellable, resumable.
- Live ledger: failed proxies retried every 30 min until 09:25 ET; Vibe-Trading failure warns; scoring tolerant to missing edge
  bars; today scored after 16:01 ET; 30-day coverage list; "calls still needed" for the proof. Bias time is 02:40 ET (D34).
- Details: docs/results/session13/AI_LEDGER.md.

## D79 (user 2026-11-10, session 13): permanent webhook URL via the user's free ngrok static domain
- Connections card "ngrok (permanent webhook URL)": authtoken (secret, encrypted, write-only) + static domain (validated *.ngrok-free.app etc.), Test button, status. Links: signup, Domains, Your Authtoken.
- Desktop app (PAYTIENCE_TUNNEL_AUTOSTART): app/tunnel.py downloads pinned ngrok 3.18.4 (sha256-checked) into paytience-data/tools, writes the authtoken to a 0600 ngrok.yml (never on the command line, every output line redacted), runs `ngrok http --url=<domain> 8000`, restarts it if it dies.
- Fallback when ngrok is not set up or keeps failing: pinned cloudflared 2025.9.1 quick tunnel + notification + Connections banner ("temporary link"); ngrok is retried every 5 min. A dead tunnel raises "No public webhook URL" (no silent failure).
- Connections shows https://<domain>/api/webhook/tradingview with "permanent — set once in TradingView" when ngrok is active. Only on Connections (not Dashboard).

D79 addendum (session 13): TradingView connected (webhook secret in indicator + CME real-time data ~$7/mo); user stays PAPER for now. Broker bridge options (not built): CrossTrade Pro ~$49/mo = supported safe option (position read-back required by live gate); Tradovate API add-on ~$30/mo only if Lucid allows (ask); TradersPost cannot read back positions. ngrok path untested against a real account.

## D80 (user 2026-11-10, session 13): UI sync with D72-D79 (no strategy, risk or projection change)
- Strategy page gate chain (/api/strategies.gate_chain) now lists exactly what applies to NOISE + PM fade: G1, pillar risk checks, OB/SMT filter (OFF, shadow-logged), MSO divergence (OFF),
  AI gate (ADVISORY, threshold strategy.ai_gate_min_accuracy editable 55-95%), and G2/G3/G4/G5/G7/fractal marked "LunqFX only". Each row: state + plain reason incl. tested result.
- Toggles added to My Settings allow-list (validated flow): strategy.structure_filters.{enabled,ob_filter,smt_filter,mso_div_filter,shadow_log}, strategy.lunqfx_structure.{enabled,anchor_stop,shadow_log},
  strategy.ai_gate_min_accuracy. Unproven toggles show a gold "unproven" badge + confirm before ON. New Strategy-page card for LunqFX D76 flags.
- Connections: CrossTrade note (needed for automated orders, reads back positions); TradersPost REMOVED from the app entirely (user: registry card, adapter, tests; live_gate broker_reads_back unchanged); ngrok card already existed (D79).
- Dashboard + Today: notice that projections assume the hindsight fade rule (D77, ~25% optimistic) until the causal rebuild is decided. Risk page: stale D52 main-strategy text replaced.

## D81 (user-approved item 14, session 14 2026-11-10): projections rebuilt on the CAUSAL afternoon-fade rule
- `main_strategy_5y.csv` now = NOISE + fade where the fade (13:00-15:29) trades only if no NOISE signal fired yet (live rule); columns d,pnl,strategy,entry_time,causal. Old stream kept as `main_strategy_5y_hindsight.csv`. Test: `tests/unit/test_main_strategy_causal.py`.
- Measured (docs/results/session14/causal_projections.md): 5y profit $25.3k -> $18.5k (-27%), win 50.0 -> 48.8%, fade alone PF 0.99 (-$432); Dashboard funded income -40..-47%, eval pass -8..-21 pts (25K Regular 56 -> 45%).
- Decisions D70 / D71 / D73 / D74 / D75-P3 hold; D75-P2 reset threshold for 100K no longer safe (IS pass -7 pts) - do not use it. Open: the fade has no demonstrated edge as live trades it (separate decision); P1 profit lock and P4 cushion sizing not re-run; paper-day parity test (item 14 step 5) not done.


## D82 (user 2026-11-10, "Yes build abc", session 16): NOISE strategy presets + profit lock
- User approved three presets (Strategy page selector, My Settings key `strategy.preset`, definitions in `config/strategy_presets.yaml`):
  A "Pro 25K classic" (NOISE $250 stop + afternoon fade ON, 1 micro; 63%/36%, Session 10), B "Pro 100K low risk" (NOISE + fade, 3 micros,
  1 micro while cushion < 50% of the loss limit; 63%/22%, Session 10) - both carry the badge "older, likely optimistic (fade measured with
  hindsight ~27% rosy; honest ~57%/42%)" - and C "Pro 150K low risk" (recommended; NOISE + D75-P1 profit lock, fade OFF, 3 micros, 1 micro
  while cushion < $2,250; 77%/18%, held-out 2024-26, Session 15).
- A preset overlays ONLY noise_cfg (stop $, profit lock), strategy.noise / pm_fade and the size tables (size_table, size_table_high) before
  validation. Kill switch, risk checks, DLL/MLL, consistency, Evaluation-Mode tables and every other safety rule are untouched (tested).
  Default = no preset ("custom", the plan file's own values); C is shown as recommended and preselected in the UI but is applied only on click.
  Selecting is a versioned, audited My Settings save; mode stays PAPER (live gates unchanged).
- Profit lock (D75-P1) is new code: `management/profit_lock.py` (pure, Decimal), wired in the order manager: at +100 pt the stop of every open
  leg moves to entry +10 pt (ratchet; stop-modify failure = existing flatten + pause); a locked-stop exit is booked as `PROFIT_LOCK` and sets
  `lock_exit` on the NOISE signal, which stops new NOISE entries that day. Config `noise_cfg.profit_lock_trigger_pts / profit_lock_pts`.
- Known gaps: the preset size row applies to every account regardless of its size (UI warns when the plan size differs); D74 AI sizing (+1 micro,
  proven ledger only) still applies on top. Details + tests: docs/results/session16/presets_build.md.

## D83 (user 2026-11-10, session 16): "AI Duo" strategy button (beside ai_bias, PAPER only, default OFF)
- Side: TradingAgents AND Vibe-Trading must both pick the same side (TA BUY/SELL, VT same side, confidence >= 60). Vibe-Trading only gives an
  opinion (LONG/SHORT/NEUTRAL + confidence), never trades. Any disagreement, failure, NEUTRAL or weak call = no trade with a reason code
  (AI_MISSING, AI_TA_MISSING, AI_VT_MISSING, AI_NEUTRAL, AI_DISAGREE, AI_NOT_STRONG).
- Entry: first 5-minute VWAP pullback close in the AI direction inside the entry window 03:00 (London open) -> 11:30 ET (My Settings
  `strategy.ai_duo_cfg.window_start/window_end`; 09:30-09:35 stays excluded; session VWAP anchored at window_start). Stop = beyond the pullback swing, capped at
  the NOISE dollar stop (config); target 2.0R (config refuses < 1.5R); fixed 1 micro. Markets MNQ and MGC (`strategy.ai_duo_cfg.markets`, AI Duo only; NOISE stays MNQ;
  an AI call is also produced for the MGC proxy GLD while Duo is on). Each market decides once a day: one trade or one SKIP row (direction NONE) with its code,
  plus an `ai_duo.decision` audit entry; `ledger.duo_decisions` / Strategy page list them.
- Hedge lock unchanged (household, EQUITY_INDEX / METALS): NOISE open opposite -> Duo Skip HEDGE_LOCK; Duo open first -> NOISE Skip HEDGE_LOCK; same-bar tie -> NOISE wins
  (it runs first); same direction allowed and flagged `agrees_with_noise`. A stopped-out signal no longer holds the lock. MGC never clashes with NOISE (different group).
- PAPER only: `paper_only` is `Literal[True]` in config and the controller refuses AI_DUO on any non-simulator account (PAPER_ONLY_STRATEGY). Untested strategy (LLM calls
  cannot be back-tested): no historical win rate is claimed. Details: docs/results/session16/ai_duo_build.md.

## D83 addendum (user 2026-11-10): AI Duo is ONE button for MNQ and MGC; per-market windows and accounts
- Windows per market in config (`strategy.ai_duo_cfg.windows`, editable in My Settings): MGC 03:00-11:30 ET (London open), MNQ 08:00-12:00 (user changed 08:30 to 08:00 the same day) ET. 09:30-09:35 stays excluded, news blackout and every gate unchanged.
- Per-market account choice (`strategy.ai_duo_cfg.accounts`, Account ids): MGC and MNQ can run on different accounts; an unassigned market avoids accounts assigned to the other market. Entering an assigned account that is not armed/selected is reported (DUO_ASSIGNED_ACCOUNT_UNAVAILABLE).
- Reward-to-risk: 1:2 preferred (target 2.0R, config), minimum 1:1.5 (config refuses lower); a setup between 1.5R and 2R is allowed and tagged "below preferred 2R" in the ledger/UI; below 1.5R = Skip RR_BELOW_MIN.

## D84 (user 2026-11-10, session 16): TradingAgents MGC research setups = part of the AI Duo button
- `ta_runner.py` gets a `research` command (still ONLY in `.venv-ta`, subprocess JSON, reusing the existing TradingAgents connection/key): gold drivers (USD/DXY, real yields, Fed/CPI calendar, risk sentiment, trend/levels) -> structured setup {side LONG/SHORT/NONE, confidence, entry zone, invalidation, target, valid-until, optional lock_price, reasons}.
- Pure `engine/ta_mgc.py` validates it and builds the plan with the same section 7 builder (stop beyond the invalidation, rr 1.5-3.0 from config, 2R preferred tag, STOP_TOO_WIDE vs the NOISE dollar stop). Vibe-Trading (existing `.venv-vt` connection) must agree on the side: ONE shared agreement function `ai_duo.agree` is used by AI Duo (MNQ/MGC daily call) and by the research setup. Every refusal is a reason code (RESEARCH_NO_TRADE, SETUP_*, AI_*, RR_BELOW_MIN, STOP_TOO_WIDE, SETUP_EXPIRED, NO_ENTRY_IN_ZONE, RESEARCH_FAILED ...).
- Each research report + Vibe opinion + decision is stored in the bias ledger (`BiasDecision` proxy `GLD.RS`, never counted toward the live accuracy proof) and shown on the Strategy page. Job runs 02:45 ET only while AI Duo is on with MGC; no key = "AI key not connected", nothing runs. PAPER only; default OFF. Details: docs/results/session16/ta_mgc_build.md. The runner's LLM step is unverified against the real TradingAgents package (not installable here) and is tested with fakes.

## D85 (user 2026-11-10, session 16): AI Duo on 150K - several positions, $250 cap, aggregate risk, trade management
- OVERRIDES section 1.7 / CLAUDE.md "max 1 open position per account" for AI Duo on accounts of size >= `big_account_size` (150,000) ONLY; every other account size and every other strategy stays at max 1 (tested). Config values: `max_open_positions` 4, `max_qty` 4 (a cap), `max_risk_usd` 250, `big_account_size`. Relayed to the build agent as the user's explicit approval ("Both"); the strategy is PAPER only.
- Safety kept: hedge lock unchanged (household, never opposite in the group); NEW aggregate check in `risk/checks.py`: open-position risk (stop distance x qty + fees + slippage) + new trade + DLL margin must fit the DLL left and the MLL kill buffer, else qty is reduced or Skip AGGREGATE_RISK_EXCEEDS_LIMITS; per-trade cap $250 (qty reduced to what fits; not even 1 micro -> STOP_TOO_WIDE), all account sizes; kill switch flattens ALL positions (tested with two open); every position keeps its own stop bracket; sizing still comes from the normal risk engine (fixed size path + drawdown scale + consistency + worst-case checks), 4 is a cap.
- Trade management for every Duo position, independently (new pure `management/trade_manage.py`, reusing `ratchet`, `runner_stop` and the profit-lock rule): break-even at +1R (entry + fee_cover_ticks), profit lock +100 pt -> entry +50 pt on MNQ (MGC `13 -> 6.5`, marked # VERIFY in config, proportional by price, unconfirmed; NOISE keeps its tested +100 -> +10), or the AI setup's own `lock_price` instead when given; trailing stop 1R behind from +1.5R. Ratchet only, never through the market (capped to the nearest valid tick under/over the current price), the rule that chose the level is logged (`trade.stop_moved` audit). Cushion brake (reused `auto_contracts`): 1 micro while cushion < 50% of the loss limit. Drawdown Guard 2-bracket mode where its own auto rule turns it on. Protective exits never wait.

## D85 addendum (user 2026-11-10, session 16): MGC step trail replaces the guessed 13 -> 6.5 pt lock
- AI Duo on MGC no longer uses the `13 -> 6.5` profit lock (it was an unconfirmed # VERIFY guess, removed). MGC now uses a STEP TRAIL: for every +60 ticks of open (best) profit the stop is raised 20 ticks above the ORIGINAL stop (n steps = n x 20 ticks; 59 ticks = no move, 60 = +20, 120 = +40, 180 = +60). Config `strategy.ai_duo_cfg.step_trail` `{MGC: [60, 20]}` = (step_ticks, raise_ticks): user-set values, no VERIFY. MNQ keeps its `lock_pts` +100 -> +50.
- Ratchet only, tick-rounded (Decimal), never at or through the current price (nearest valid tick behind it, logged `STEP_TRAIL+MARKET_CAP`); protective stop modify, never waits. If the AI setup gives its own lock level (`lock_price`) it is used INSTEAD of the step trail once price has passed that level (until then the step trail holds, so the position is never less protected); still ratchet-only. The rule that chose the level (`BREAKEVEN` / `STEP_TRAIL` / `LOCK_AI` / `TRAIL`) is logged in the `trade.stop_moved` audit entry. $250 max risk per trade with micros is unchanged. Break-even at +1R and the 1.5R/1R trail stay.
- Review fixes (docs/results/session16/review.md): NOISE profit lock capped behind the market; AI lock level only once passed; pending entries count in the aggregate risk; one flatten fill split by quantity across several positions on an account.

## D86 — AI Duo back to 09:36–11:30 ET for MNQ and MGC (user, 2026-11-10)
User: "Go back to best hours". The session 16 window study (docs/results/session16/ai_duo_window) found 03:00 starts lose
the edge (70%-accuracy bound, 2024–26: 09:36–11:30 +$18,993 PF 1.40 vs 03:00–11:30 +$899 PF 1.03). Default
strategy.ai_duo_cfg.windows = MGC 09:36–11:30, MNQ 09:36–11:30 (still editable in settings). Supersedes the D83 addendum hours.

## D87 (user 2026-11-10, "yes implement all"; consistency reading confirmed: best day <= 40% of total profit / of target): "Fast Evaluation" option
- EVAL stage ONLY (non-negotiable 10; pure check `risk/fast_eval.fast_eval_effective`, tests for FUNDED/LIVE), master switch default OFF, PAPER like everything else. Enable = Impact Preview + typed "ENABLE FAST EVALUATION" (same pattern as Evaluation Mode); disable = one click. Risk page card "Paytience · Fast Evaluation".
- Four mechanisms, each with its own config switch + parameters (`fast_eval:` block in config/rules/*.yaml, editable keys `fast_eval.*` in My Settings): (1) cushion size ladder, (2) day-cap harvesting (tighten-only), (3) early-evaluation tier, (4) quality-day filter. Size never rises after a loss; no martingale, no pace escalation.
- Defaults from the study (docs/results/session16/fast_eval/README.md, reading A, held-out, SIMULATED/unproven): Flex 150K ladder 1->2 micros while cushion >= 50% of the loss limit (68%/1% -> 87%/8% pass/bust, median 505 -> 275 sessions); Flex 50K skip the day after a losing day (40%/23% -> 46%/28%, slower 154 -> 205); 100K plain 1 micro; 25K none ("no safe speed-up found - 25K busts 55-60%"). Harvesting and early tier: no measured benefit -> available, OFF. Pro plans: not studied, all OFF.
- Unchanged: kill switch, DLL/MLL, day stops (only tightened), pause floor, hedge/news/flat rules, gates, R:R, consistency cap. Numbers shown in the preview live in config/fast_eval_study.yaml.
- Build notes: docs/results/session16/fast_eval_build.md.

## D88 — Token-based auto-update for the Windows desktop app (user approved, 2026-11-10)
- New optional connection "GitHub (app updates)": read-only fine-grained token (Contents: Read-only on
  paysh-wrap/opogabuuga), encrypted like every key, write-only, never logged or returned. The app works without it.
- The workflow writes desktop/version.json (commit SHA + build time, bundled via the spec) and puts `commit: <sha>`
  in the `desktop-latest` release body. Version shown on Settings → App version.
- Check on start (desktop app + token only) and via "Check for updates". Newer = different commit AND asset built
  after this build. Banner "Update available — Install now?"; nothing installs without the user's click.
- Install: blocked while any position is open, any account is armed or automation is not OFF (reason shown).
  Download via asset API → paytience-data/updates/, verify size + sha256 (GitHub digest), extract to staging, write
  apply-update.bat: waits for Paytience to exit, moves Paytience.exe + _internal to updates/old-<ts>, moves the new
  files in (paytience-data never touched), starts the new app, waits ≤ 120 s for healthy.flag (written by the new
  app on its first healthy start, which also deletes old-*), else restores the backup and starts the old version.
  Every step logged (updates/update.log); any failure = banner + log + notify + old version kept.
- Code: backend/app/updater.py, backend/app/api/updates.py, frontend/src/components/UpdatePanel.tsx,
  tests backend/tests/integration/test_updater.py.

## D89 (user-approved 2026-11-11, session 17): Lucid OFFICIAL payout-consistency rule + N6 fix
- Source: Lucid support "Consistency Percentage" (2026-08-26). LucidPro FUNDED only. It is payout ELIGIBILITY, not a breach: largest single-day profit / account profit since the last payout must be <= limit to REQUEST a payout; the cycle starts again after every processed payout; not applied on LIVE; Pro EVAL, Flex and Daily are unchanged (their yaml has no `funded.payout_consistency`).
- Numbers live only in the Pro rules yaml (`funded.payout_consistency: {pct: 40, legacy_pct: 35, legacy_cutoff: 2025-11-28T15:00:00-05:00}`, generated by scripts/make_plans.py, validated by `PayoutConsistencyCfg`: tz-aware cutoff, legacy not looser than pct).
- Per-account purchased/reset date (`accounts.purchased_at`, migration c5d9e3f7a2b4; Accounts page date field, audited PATCH). Date on or before the cutoff -> 35%; after -> 40%; UNKNOWN -> stricter 35% and a gold VERIFY badge until it is entered.
- Pure `risk/consistency.py`: `payout_consistency` (cycle profit = sum of day profits incl. losing days; "exactly at the limit" counts as eligible = VERIFY; `needed_cycle_profit` rounds UP to a whole dollar so it is never understated; `still_needed`), `payout_limit`, `payout_rule_applies` (FUNDED only), plain-text explanation. Service `payouts/service.py`: cycle = since last processed payout (else stage start), `plan_for` returns CONSISTENCY (no payout proposed) while unmet, and `POST /api/payouts/{id}/status -> submitted` is refused with 409 while unmet. "What is still needed" on Payouts (card, `GET /api/payouts/consistency`), Dashboard (per account) and Accounts.
- N6: for fixed-size strategy trades (NOISE etc.) the pre-entry "TP reward must fit the cap" fit is skipped (the far safety TP is not the exit, so it rejected every entry); instead no entry opens at/after the cap or the day stop, and the watchdog (`Controller._monitor`) flattens the account's strategy trades as soon as today's realised + open profit reaches the consistency day stop (`live_day_stop_hit`, uses the harvest-tightened limit; protective, never waits). No cap was loosened: LunqFX trades keep the TP-reward fit.
- Assumptions (VERIFY with Lucid): equality at the limit is eligible; cycle = closed trades after the last processed payout, grouped by CME session date; the Accounts date picker stores 12:00 ET of the chosen day (a purchase on the cutoff day itself therefore counts as <= cutoff = stricter 35%).

## D90 (user-approved 2026-11-11, session 17): Telegram removed everywhere (Discord stays)
- Removed the Telegram connection (registry entry, tester, tests, UI sample text, README mention). Discord (webhook URL) is unchanged. Migration d6e0f4a8b3c5 deletes any stored Telegram credential from `api_credentials` (tested; Discord rows kept). Historical docs (docs/PHASE0.md Q&A, MASTER_PROMPT_v9.2.md, HANDOFF.md, older results) still mention it as history and were not rewritten. No other code path sent Telegram messages.

## D91 (user-approved 2026-11-11, session 17): BigBeluga MSO removed from the default engine (config switch `indicators.mso.enabled`, default false)
- `indicators.mso.enabled` (rules yaml, `MsoCfg`, default false; all 8 offered Pro/Flex plans say false, `make_plans.py` writes false). Off means: gates G4 (MSO structure), G5 (CHoCH/BoS) and G6 (opposing divergence) are NOT evaluated and do not appear (engine, stored gate chain, Strategy page, gate chain card); the score drops its three MSO components (structure after sweep, oscillator strength, HTF MSO agrees) from BOTH earned and maximum points, so it is renormalised to 100 over the rest (CISD before C2 close, own T2 rate, bias; session-open/SMT unchanged); the D36 "no structure break -> closer target" cap and the MSO divergence veto of the structure filter (D77) and the half-off defence (MSO trend flip + CHoCH) are inert.
- ICT/LunqFX fractal model stays. LunqFX without MSO is UNTESTED -> `signals/service.py` evaluates it as SHADOW only whenever MSO is off, even with the LunqFX button ON (`skip_reason MSO_DISABLED`, never PASS, never an order; execute refuses it; the Strategy page shows "SHADOW ONLY"). NOISE / PM_FADE / AI Duo never used MSO and are unchanged.
- Heartbeats never required an `mso` snapshot (optional field); tested: accepted, and MSO events sent by an old TradingView alert are still accepted but cannot change any outcome while off.
- The legacy `lucid_daily_25k.yaml` (not offered; test baseline) keeps `enabled: true` so the existing MSO regression tests still run unchanged; new tests cover the disabled path. The Pine bridge and the backtest MSO engine are left in place (opt-in path); with MSO off a backtest of LunqFX yields shadow-only signals.

## D92 (user-approved 2026-11-11, session 17): Strategy button "NOISE + AI Duo — split risk 50/50" (default OFF)
- Setting `strategy.noise_ai_split` (default false, versioned My Settings key) + `strategy.noise_ai_split_share` 0.5 (plan file, validated 0 < share <= 0.5). The card turns NOISE and AI Duo on with it (like the MAIN card). It is "in effect" only while the flag AND `strategy.noise` AND `strategy.ai_duo` are on (pure `risk/split_risk.split_active`); NOISE alone stays the main strategy and is unchanged while the button is off.
- Per side (NOISE, AI_DUO): contracts = half, rounded DOWN, minimum 1 micro (`split_contracts`, applied after every other size rule incl. tables, brakes, AI sizing, Fast Eval and the 150K Duo size), and a per-side daily loss budget = half of the account DLL (`split_budget`): realised loss today of THAT strategy (from its plan rows, `state.strategy_day_pnl`; profits never add room) + the risk still open on its positions + the new trade's worst case + the DLL safety margin must fit it, else `SPLIT_BUDGET_EXCEEDED` (new `TradeLimits.side_budget_left`, check "split_budget" in `pretrade`). Tighten-only: every other check (DLL/MLL, kill distance, consistency, day stops, max positions, news, flat) still runs; each use is audited (`trade.split_risk`).
- AI Duo stays PAPER only: `ai_duo_cfg.paper_only` is still `Literal[True]` and the controller refuses AI_DUO on any non-simulator account (`PAPER_ONLY_STRATEGY`) with the split on (tested). Hedge lock unchanged (tested: NOISE long open -> Duo short = HEDGE_LOCK).
- Assumptions (VERIFY with the user): the split is applied to NOISE on every account, also non-paper ones where AI Duo cannot trade (NOISE then simply runs at half size / half DLL budget: conservative); an account without a DLL gets the half size but no budget check; the budget is half of the account's own DLL limit (not of today's remaining DLL). Not measured: the AI half cannot be back-tested, so the card shows no win/pass numbers.
## D93 (user-approved 2026-11-11, session 17): "Mission control" UI look + mandatory-connection highlight and checklist
- Look: docs/results/session17/ui_concepts/mission.html applied app-wide by one stylesheet loaded after index.css
  (frontend/src/mission.css, scoped by the `.mission` class on Layout): mono uppercase gold page labels rendered as
  "PAYTIENCE · <PAGE>", every card a rounded mission tile, pill nav, wider canvas (1500 px), phone bottom dock
  (components/MobileDock.tsx; the full scrolling nav stays). Dashboard hero = components/MissionBento.tsx (cushion gauge
  and day P&L vs DLL for the account closest to its drawdown limit, safety tile linking to Automation, today, balance)
  from /api/dashboard only. Strategy and all other pages get the look through the shared CSS (no page rewrites).
- §18 kept: the concept's grey "muted" text became blueLight; red/green only as the small status dots; P&L keeps ▲/▼ and
  sign. New theme.ts tokens: `mandatory` (#FFC93C, gold family, AA on every surface, tested) and `mission.*` surfaces
  (backgrounds only). No web fonts are downloaded (offline desktop/WebView): font stacks fall back to system fonts.
- Mandatory to trade an EVAL or LIVE account (standout `mandatory` colour + "MANDATORY · EVAL/LIVE" tag on the
  Connections cards; lib/mandatory.ts): broker order route (CrossTrade or Tradovate — Lucid has no API, §1.3), TradingView
  webhook heartbeat (only live signal source, §1.1), webhook secret, public HTTPS URL (ngrok, or own tunnel / Cloudflare
  fallback), economic calendar (§15 "no calendar = no trading"), external-positions attestation (§1.11), clock sync
  (pre-flight < 2 s) and the last pre-flight result (server refuses SEMI/FULL without it). Optional, normal colour:
  Discord/notifications, AI keys (TradingAgents, Vibe-Trading, Alpha Vantage, FRED), Trading-R1, Databento/OpenBB/Fincept,
  Lucid link, GitHub updates.
- "Mandatory connection checklist" (components/MandatoryChecklist.tsx) on Dashboard and Connections, from
  /api/connections, /api/webhook/status and /api/today/plan (last pre-flight, never triggers one). Anything the API does
  not report is "unknown" with the reason. "Ready to trade EVAL/LIVE": NO if any item is missing; NOT CONFIRMED if
  nothing is missing but something is unknown; YES only if all are OK.
- Known gaps (for the user): the server's pre-flight feeds clock_drift_s = 0.0 (not measured), so clock sync always
  shows "unknown" and the line cannot reach YES until drift is measured; pre-flight still requires a daily bias, so in
  practice TradingAgents (classified optional per the user) can still block SEMI/FULL via the pre-flight row; Tradovate
  credentials cannot be tested here (shown "unknown" when only Tradovate is saved).

## D94 (user-approved 2026-11-11, session 17): Trading-R1 as an INFORMATION-ONLY "Research" card
- What: TauricResearch/Trading-R1 (`trading-r1==0.1.1`, PyPI, Apache-2.0 — attribution kept) answers a free-text
  research question; the answer is shown on the Strategy page in the "Research · Trading-R1 (optional)" card with the
  visible label "Information only — never triggers or gates a trade". It has NO effect on any gate, score, bias, size,
  order or automation (app/research/ is not imported by engine/, risk/, management/, phases/, bias/ or signals/).
- Isolation (docs/results/session17/trading_r1/FINDINGS.md): own venv `.venv-tr1` (`make tradingr1`, optional, not in
  `make install`, ~400 MB); never imported in the API process. `app/research/trading_r1.ServeRunner` starts
  `trading-r1 serve` on 127.0.0.1 (free port, random bearer token via TR1_API_TOKEN), POSTs /research
  (mode research, profile anthropic, stream false), then kills the process group. TR1_HOME = `<tr1_root>/data/tr1`
  (desktop: paytience-data/data/tr1 via PAYTIENCE_TR1_ROOT). Child environment built from scratch: only
  ANTHROPIC_API_KEY (by env, never its plaintext credential store) + PATH/proxy basics — no TAURIC key, so sync is
  never configured; daemon, channels and sync subcommands are never called.
- Key: API Keys page provider `tradingr1` (write-only, encrypted like every other key; optional, normal colour).
  Missing venv or key → card says "not configured"; no mock data. Last answer kept in memory only (not persisted).
- Known gaps: ServeRunner itself is untested here (needs the real venv + a key); unit/integration tests use a fake
  runner. Answers are LLM output from a web-browsing agent (prompt-injection risk) and are not backtestable — advisory
  text only. The desktop app does not auto-install .venv-tr1.

## D95 (user-approved 2026-11-11, session 18): Strategy button "Order Flow" — UNVERIFIED, PAPER accounts only (default OFF)
- User: "build no matter what" although the order-flow study is blocked (docs/results/session18/order_flow/RESULTS.md:
  Databento locked, no tick data). **No order-flow backtest exists**; the card shows no numbers and the badge
  "UNVERIFIED · paper only".
- Signal source: TradingView webhook only (non-negotiable #1). `pine/Paytience_OrderFlow.pine` (original code, PERSONAL
  USE ONLY) computes per-bar volume delta from lower-timeframe up/down volume, session cumulative delta and a session
  volume profile (POC / value area) and sends `event: "ORDER_FLOW"` alerts (id `<ticker>-TIGHT-<time_close>-ORDER_FLOW-
  <DIRECTION>`, webhook secret) for ABSORPTION, DELTA_DIVERGENCE, STACKED_IMBALANCE (intrabar proxy), SWEEP, POC_MAGNET
  with entry, defended level, stop and 2:1 target. TradingView delta is an approximation, not true aggressor data.
- Backend: `engine/order_flow.py` (pure, Decimal) rebuilds the plan and never trusts alert prices: stop = defended −
  sign × buffer_ticks (1) tick, rounded away from entry; risk 8–120 ticks; TP = 2R rounded toward entry; rr ≥ rr_min
  (≥ 1.5, config refuses lower). Skip codes OF_UNKNOWN_SIGNAL / OF_BAD_PRICE / OF_LEVEL_WRONG_SIDE / STOP_INVALID /
  STOP_TOO_TIGHT / STOP_TOO_WIDE / RR_BELOW_MIN (audited `order_flow.skip`), gate SKIPs OUTSIDE_WINDOW / NEWS_BLACKOUT /
  CALENDAR_MISSING / HEDGE_LOCK / OF_POSITION_OPEN / OF_DAILY_CAP (3/day). `strategy_service.run_order_flow`, TradePlan
  mode ORDER_FLOW, 1 micro fixed. `OrderFlowCfg` refuses paper_only=false or contracts≠1; the controller refuses any
  non-paper account (PAPER_ONLY_STRATEGY, tested). DLL, consistency, household hedge lock, news/flat times unchanged.
- Settings key `strategy.order_flow` (My Settings, versioned). Known gaps: the Pine script has static tests only (no
  Pine compiler here) — compile it once in TradingView; no performance evidence of any kind.

## D96 (user 2026-11-11, session 18): MGC (micro gold) back ON for the ORDER FLOW strategy only — user override of D55
- User instruction: turn MGC back on for Order Flow only. **Override of D55 ("MGC disabled in every Pro/Flex plan") for
  Order Flow ONLY.** The global switch `instruments.MGC.enabled` stays **false** in every plan, so NOISE, PM fade,
  Opening-drive, AI-only, LunqFX and manual orders keep MGC off exactly as before (AI Duo keeps its own D83 markets list).
- Per-strategy switch: plan file `strategy.order_flow_cfg.instruments` (validated: MNQ and/or MGC, no duplicates, each
  must exist under `instruments:`). Pro/Flex plans: `[MNQ, MGC]`; legacy Daily file unchanged (`[MNQ]`, code default).
  `run_order_flow` passes `enabled = symbol in instruments` to the shared G1 gate (window / calendar / news unchanged).
- Unchanged: default OFF, UNVERIFIED (no order-flow backtest of any kind, MNQ or MGC), PAPER accounts only
  (PAPER_ONLY_STRATEGY), 1 micro fixed, rr ≥ 1.5 (2R target), DLL / consistency / fixed_contracts worst-case checks,
  household hedge lock (MGC = METALS super-group, separate from EQUITY_INDEX) + the signal-level lock vs AI Duo MGC.
  Tick size / tick value / fee come from the MGC instrument config (0.10 / $1.00 / $1.60 VERIFY); the market's own
  `min_stop_ticks` (MGC 16) now tightens the order-flow risk floor (max of the two — tighten-only).
- New: `order_flow_cfg.flat_at` "16:00" — every open order-flow position is flattened at 16:00 ET (reason OF_FLAT_1600,
  runs even with the button off; the global 16:40 / 16:44 flats still apply).
- Pine: `pine/Paytience_OrderFlow.pine` runs on MNQ1! or MGC1! only (runtime.error otherwise); `MGC1!` maps to MGC.
  Any future MGC research must use Databento `MGC.v.0` (volume roll), never `MGC.c.0`.
- UI: the Order Flow card shows "Trades: MNQ + MGC · PAPER accounts only · flat 16:00 ET · 1 micro" (from the plan).
- Known gaps: no backtest; Pine still not compiled here (static tests only); MGC order-flow alerts untested live.

## D97 (user 2026-11-11, session 18): never show/serve a stale Paytience again (old server or old UI)
- Cause of the first bad manual update: an OLD Paytience kept answering :8000 (and/or a cached old index.html), so the new start looked like "the old app". Fixed on five levels:
- 1. Desktop start (`desktop/paytience_app.py`, logic in `backend/app/portguard.py`): before migrate/uvicorn the port is checked. Free -> go. Held by something answering `/api/health` as `app == "paytience"` -> ask it to exit via the local-only `POST /api/system/shutdown` (per-process secret in `paytience-data/run/shutdown.token`, loopback peer AND no proxy/tunnel header, endpoint inert outside the launcher), wait <= 8 s; else terminate exactly that verified PID (`netstat -ano` + `tasklist` + `taskkill /T /F`, no psutil; never our own PID; refused if the listener is not the process that answered); total budget 15 s. Held by anything else, or not freed -> clear message "Port 8000 is held by <name> (PID n); close it and start Paytience again." (console + Windows message box), exit code 2. The guard runs again right before binding (the AI-tool install can take minutes). The browser is only opened when `/api/health` reports OUR pid (an old server answering is not "ready").
- 2. `/api/health` (unauthenticated) now returns `build {commit, built_at}`, `started_at`, `executable` (name, e.g. Paytience.exe). `pid` and the full `executable_path` only for a genuinely local request (never through a tunnel).
- 3. UI: build commit embedded via vite `define` (`__UI_COMMIT__`: `VITE_UI_COMMIT` / `GITHUB_SHA` / `git rev-parse HEAD`, else "dev" = no comparison). Gold sticky banner "You are looking at the OLD interface (UI x, server y) — Reload" (one-click hard reload: unregisters the service worker, clears caches, cache-busting URL) on every page incl. Login; footer on every page "Server: Paytience.exe · build x · started t · UI y". Service-worker cache name bumped to v2 so old shells are purged.
- 4. `index.html` + SPA fallback `Cache-Control: no-store`; `sw.js`/manifest/icons `no-cache`; `/assets/*` (content-hashed) `public, max-age=31536000, immutable`.
- 5. Updater: install writes `updates/expected-commit.txt`; `on_healthy_start(updates_dir, running_commit)` confirms (healthy.flag) only when the running commit matches, else writes `unhealthy.flag` -> the .bat rolls back at once, restores the backup and sets update-failed.txt. The .bat additionally `curl`s `/api/health` after the healthy flag and requires the new commit (skipped, never a false rollback, if curl is missing). Flags are cleared at the start of each update.
- Tests: backend/tests/unit/test_portguard.py, backend/tests/integration/test_build_guard.py, frontend/src/components/BuildGuard.test.tsx. NOT testable here: real Windows behaviour (netstat/tasklist/taskkill output, MessageBox, the .bat with curl/findstr, PyInstaller exe) — reasoned and unit-tested with injected fakes only; try it once on the Windows machine (start Paytience twice; run an update).

## D98 (user-approved 2026-11-11, session 18): "Order Flow" chart page — ORIGINAL footprint-style view, ESTIMATED from bars
- User asked for a DeepCharts-style order-flow chart. Built as an ORIGINAL implementation (no vendor code, branding or look).
- Page `/orderflow` (nav "Order Flow", tab "Paytience · Order Flow"), MNQ and MGC, per CME session (18:00 → 17:00 ET):
  candlesticks + bar-delta histogram, cumulative delta (CVD), footprint grid (canvas; sell × buy per price row per bar, last
  bars that fit the width — phone width shows fewer bars), session volume profile (POC / VAH / VAL 70% / HVN / LVN), prior
  session POC/VAH/VAL, round numbers (MNQ 50, MGC 10 — display settings, not rules), premium/discount shading vs the
  prior value area, and markers for stored ORDER_FLOW webhook alerts (D95 kinds: absorption, exhaustion = delta
  divergence, aggression = stacked imbalance, sweep, POC magnet). Display only — nothing on the page sizes or trades.
- Data: ONLY the 1-minute bars the app already holds (`bars` table, heartbeat/replay bars). No external data, no scraping.
- HONESTY: without tick data the per-price buy/sell split is ESTIMATED (volume spread evenly over the bar's rows; buy share =
  close location in the range; tick rule vs previous close when high = low). Every panel shows the badge
  "ESTIMATED from bars — not true order flow"; responses carry `source: "estimated" | "tick"`. `engine/footprint.py`
  (pure, Decimal) accepts real aggressor-side levels per bar (`BarIn.ticks`) and then marks the bar `source = "tick"`, so a
  real tick feed can be plugged in later without changing the API or UI.
- Code: backend/app/engine/footprint.py, backend/app/api/orderflow.py (`GET /api/orderflow?symbol=&session=`),
  frontend/src/lib/orderflow.ts, components/OrderFlowChart.tsx, pages/OrderFlow.tsx. Tests: tests/unit/test_footprint.py,
  tests/integration/test_orderflow_api.py, frontend/src/pages/OrderFlow.test.tsx.
- Known gaps: canvas drawing and the lightweight-charts rendering are not exercised in jsdom (mocked) — check the page once in a
  browser; no tick feed exists yet; the estimated split cannot show true absorption/imbalance inside a bar.

## D99 (user 2026-11-11, final update): only MANDATORY connections block live start; rule-compliance matrix
- Pre-flight/arming: only mandatory items (broker route, TradingView heartbeat + webhook secret, public URL, calendar, positions
  attestation, clock sync, last pre-flight) can fail it. Optional items (TradingAgents bias, AI keys, Discord, Trading-R1, data vendors,
  update token) are warnings only: bias-dependent strategies skip/shadow, others trade. No mandatory or money/Lucid check loosened.
- Clock drift is now measured by the server (monitor/clocksync.py); it blocks only when the drift is KNOWN > 2 s, otherwise "unknown" + notice.
- New test matrix (tests/integration/test_rule_matrix.py): every strategy x every plan (Pro/Flex/Daily 25K-150K) x EVAL/FUNDED — caps from
  config, worst-case stop within DLL/MLL room, 1 open position, hedge lock, 16:00 flat order, Order Flow/unverified strategies paper-only.
- Finding fixed: ORDER_FLOW was missing from the controller's fixed-size table (would have raised KeyError on the first Order Flow signal) —
  now uses order_flow_cfg.contracts (1 micro).

- D100 (user 2026-11-11): the AR Model (Creamer) order-flow course is the MAIN source of the Order Flow strategy
  (environment → location → path → confirmation; docs/results/session18/order_flow/AR_MODEL_RULES.md). Casper 4h, Mind
  Math Money, ICT, SMC, volume profile etc. are STUDY references only (may refine, never override AR Model rules).
  Safety unchanged: still UNVERIFIED → paper-only, default OFF until proven on real tick data (non-negotiable 5 /
  win-rate rule); NOISE stays the live main strategy until Order Flow beats it on held-out data.

## D101 (session 18, per D100): Order Flow strategy rebuilt around the AR Model — still UNVERIFIED · paper only · default OFF
- Layers (engine/order_flow.check_ar, pure, 100% covered; skip codes audited as `order_flow.skip` with `layer` + the alert's
  layer values; shown on /orderflow): 1 ENVIRONMENT (always on) COMPRESSION → OF_COMPRESSION, env not in `allowed_envs` →
  OF_ENVIRONMENT · 2 LOCATION (switch `location_filter`) fib depth outside fib_min–fib_max (0.705–0.886) or wrong value-area
  side (`value_side` OUTSIDE_VALUE: LONG below VAL / SHORT above VAH) → OF_LOCATION · 3 PATH (switch `path_filter`) unknown →
  OF_PATH_UNKNOWN, a trade WITH the move at/beyond `path_block_zone` (MAX) of the Asia + ATR(20) zones → OF_PATH_EXHAUSTED ·
  4 CONFIRMATION (always on) no/late confirmation candle (`confirm_max_age_min` 3) → OF_NO_CONFIRM; `require_real_delta` →
  OF_DELTA_ESTIMATED. An alert without AR fields (old indicator) → OF_NO_CONFIRM (`required`). Stop now anchored beyond the
  absorption zone (absorption_low/high) — risk bounds / STOP_TOO_WIDE / rr ≥ 1.5 unchanged.
- Config: `strategy.order_flow_cfg.ar` (ArModelCfg) with validators (fib zone inside 0.5–0.886, COMPRESSION not allowed by
  type, path block ≤ MAX, confirm age 1–15, be_after_r 0.25–3); defaults written in all 9 plan files (Daily gets a `strategy:`
  block with only order_flow_cfg.ar). Gates only ever remove trades.
- Study verdict (docs/results/session18/ar_model/RESULTS.md, ESTIMATED 1m delta): the full 4-layer model did NOT beat NOISE;
  location and path did not help on bar data, environment helped a little; only MGC AM environment + confirmation (k = 1.5,
  limit at est. POC, fixed 2R) was a shadow candidate. Hence location/path are separate switches (ON by default = teacher's
  model; real delta may change the verdict). No live parameter set; the button stays default OFF.
- Pine (pine/Paytience_OrderFlow.pine): REAL delta + stacked diagonal imbalances via `request.footprint` when available, else
  estimated lower-timeframe delta, labelled `delta_source` real|est; 5m environment classifier, 15m swing fib + fixed-range
  VAH/VAL with close-beyond-0.886 invalidation, Asia range + ATR(20) zones (study calibration), confirmation candle then
  pullback entry candle; new alert fields env, location_zone, fib, value_side, path_zone, path_side, delta_source,
  confirm_time, absorption_low/high, stacked (old fields unchanged, id still ends -DIRECTION).
- Trail rule (behind the last closed 5m/15m candle, BE after be_after_r R, ratchet only, never through the market):
  `order_flow.trail_stop`, pure + tested, NOT wired — the order manager has no 5m/15m candle feed for order-flow positions
  (clean hook missing); positions keep the broker bracket + 16:00 flat.
- Known gaps: Pine NOT compiled here (static tests only) — the `request.footprint` / `volume_row` method names are from the
  Pine v6 docs as we know them; if TradingView refuses them, set `footprint fp = na` (estimated only). No real-delta test.
- D102 (user 2026-11-11, typed: "Make no strategy stay paper only"): no strategy is FORCED paper-only any more. Order Flow,
  AI Duo, AI bias, Opening-drive and the afternoon fade ship `paper_only: false` (config defaults); the validators that forced
  it (`OrderFlowCfg` paper_only must be true, `AiDuoCfg.paper_only: Literal[True]`) are gone. The controller's
  PAPER_ONLY_STRATEGY check stays as a plan-file OPT-IN (tighten-only). UNCHANGED: default PAPER mode,
  PAYTIENCE_ALLOW_LIVE=true + Settings toggle + typed "I ACCEPT LIVE RISK" + Live-Readiness Checklist, VERIFY badges, every
  risk/DLL/MLL/consistency/hedge/news/flat rule, Order Flow fixed 1 micro (validator), rr floors. UI: "paper only" labels
  removed, UNVERIFIED badges kept. Rule matrix: `test_no_strategy_is_forced_paper_only_per_plan` + opt-in check.
  Supersedes the paper-only parts of D55/D56/D83/D92/D95 and CLAUDE.md's "AI Duo stays paper-only".
- D103 (user 2026-11-11): each desktop build opens under its own browser origin http://paytience-<commit7>.localhost:8000
  (desktop/paytience_app.py ui_url(): paytience-<commit7>-<build time>; after "Install now" the page itself jumps to the new name, frontend uiOrigin()); *.localhost resolves to this PC, so an old build's cached page/service worker can never
  show a blank or stale UI for a new one. Health checks stay on 127.0.0.1. Browser login/cookies are per name → sign in again after an update.
- D104 (user 2026-11-11): TradingAgents + Vibe-Trading auto-install fixed. A venv counts as installed only with its `.paytience-ok`
  marker (written after a successful install) or a working import — a half-built venv (install killed, window closed) is rebuilt,
  not skipped forever. Installs run in a background thread so the dashboard opens at once; retried on EVERY start (needs internet).
- D105 (user 2026-11-11): "Remove LunqFX". The LunqFX fractal confluence strategy is gone from everything the user sees and
  from runtime: Strategy-page button, LunqFX gates panel (G2/G3/G5/G7, fractal agreement, "LunqFX only" badges, structure-filter
  card), the strategy catalog row, the Connections indicator card, `strategy.lunqfx` + `strategy.lunqfx_structure.*` settings
  and the key in all plan yamls. The TradingView webhook acknowledges LunqFX fractal alerts with 200 `{ignored, code
  LUNQFX_REMOVED}` (nothing stored, no banner); `signals.service.process` / the confluence evaluation is no longer called, so
  nothing can trade or shadow-trade LunqFX. Old plan files / stored settings that still carry the keys load fine (ignored by
  StrategyCfg). Deleted: engine/lunq_structure.py + its test. Left DORMANT (pure, unused at runtime; deleting touches
  shared types/tests and risked the risk/phase code): engine/confluence.py, engine/state_machine.py,
  indicators/lunqfx_fractal.py, bigbeluga_mso.py, backtest/parity.py, Cooldown table/API. Risk/phase/management untouched.
  Tests (D105 follow-up): LunqFX-only tests deleted; the safety/infra tests (automation, kill switch, restart recovery,
  watchdog, reliability, every stage, news flatten) now get their tradeable signal from a direct fixture
  (tests/integration/test_signals_flow.py `confirm`: PASS signal + §7 plan from engine/trade_plan) dispatched through
  the real `app.api.webhook.dispatch_updates` (SEMI approval / FULL execute) - same controller/risk/OM path, same
  assertions.
- D106 (user 2026-11-11): "Remove all unnecessary gates and have each strategy have different gates". The generic gates
  panel (GateChain: G1 / RISK / OB / G6 / AI rows "for NOISE + afternoon fade") and the Signals page's fixed G1–G8
  columns are gone. New read-only `GET /api/strategy-gates` (backend/app/api/strategy_gates.py; pure `describe`,
  `lucid_rules`, `evaluate`) lists, per kept strategy (NOISE, Afternoon fade, Opening drive, AI only, AI Duo, Order Flow),
  ONLY the checks its own code in signals/strategy_service.py + engine/* makes, in that order, every number from the live
  config (e.g. NOISE: decision bar, warm-up/roll guard, noise-band breakout, entries/day, window, AI block advisory;
  exits VWAP/band trail, $ stop, flat; Order Flow: AR environment → location → path → confirmation (location/path only
  while their switches are on), stop + R:R plan, window, one position, daily cap). Live status from that strategy's
  latest signal (Order Flow: or its newer audited `order_flow.skip`): earlier gates PASS, the gate owning the skip
  code FAIL, later NOT_REACHED; window/news/hedge/risk codes FAIL the strategy's "Lucid rules" step. Off-by-default
  study filters (D76 OB/SMT) appear only while switched on. Firm/safety checks (news + calendar, DLL/MLL, consistency,
  hedge lock, kill switch, positions per account, flat times, pre-flight) are shown ONCE as "Lucid rules (always on)",
  locked. Display only: no backend gate, risk or safety logic changed. The AI proof-threshold editor moved to the NOISE
  card. Left for the test owner: `/api/strategies` still returns the unused `gate_chain` (tests test_bias_ledger /
  test_mso_disabled read it) — remove together with those asserts.
- D107 (user 2026-11-11): "Remove opening drive". The Opening-drive pullback strategy (OPEN_DRIVE, D55) is removed like
  LunqFX (D105): Strategy-page button/catalog card, `strategy.open_drive` (My Settings key) + `strategy.open_drive_cfg`
  (OpenDriveCfg) and the `open_drive: false` line in the 8 Pro/Flex plan yamls, strategy_service routing
  (`run_open_drive`), the controller's OPEN_DRIVE strategy mode / fixed size / limit entry, the per-strategy gates card
  (api/strategy_gates.py) and UI/docs text. Deleted: engine/open_drive.py + tests/unit/test_open_drive.py and the OPEN_DRIVE
  service test / rule-matrix cell. Old plan files / stored settings with `open_drive` / `open_drive_cfg` load fine (ignored
  by StrategyCfg, like the LunqFX keys). A stored OPEN_DRIVE signal can no longer be executed (NO_PLAN). Safety unchanged:
  the "OD" tag stays in Order Flow's signal-level hedge-lock list (a legacy open position still locks), global flat
  times / watchdog / kill switch / risk untouched. Same change: the D92 split card is labelled "NOISE + AI Duo — 50/50
  risk split" and the per-strategy gates view shows it with both sides (NOISE side, AI Duo side, 50/50 budget
  SPLIT_BUDGET_EXCEEDED, Lucid rules); behaviour unchanged.
- D108 (user 2026-11-11, "implement 1st transcript knowledge too"): the Casper / Jesse Rogers 4h order-flow course
  (docs/results/session18/order_flow/TEACHER_RULES_4H.md) is added as REFINEMENTS of the AR Model Order Flow strategy
  (D100: refine, never override). Plan file `strategy.order_flow_cfg.casper`, each rule its own switch, checked after the
  AR layers (engine/order_flow.check_casper / casper_round_stop, layer CASPER): PRICE_CONFIRMS (entry candle closes away
  from the trapped side, ≥ close_pos_min 0.5–0.9 of its range; ON — tightens) · STACKED (STACKED_IMBALANCE needs
  ≥ min_stacked 3–6 imbalances in a row; ON — tightens) · CVD (sum of delta over the last N bars moves with the trade;
  OFF) · CONDITION (no trade against RTH open vs PRIOR RTH value area 09:30–16:00 ET; OFF) · BUNCHED (no trade when the
  prior value area < min_va_width_atr × daily ATR(20); OFF) · ROUND_STOP (stop 1–3 ticks beyond a nearby round number,
  MNQ 50 / MGC 5, re-checked against max risk and R:R; OFF — it widens the stop). Codes OF_CASPER_<RULE>; an active rule
  whose field the alert lacks skips (no silent pass). Pine sends close_pos, cvd_slope, open_vs_value,
  prior_va_width_atr. Not implemented (not mechanical / no data): gamma, heat map / DOM, trailing behind balances
  (AR trail stays), half-risk feeler trades, "one more attempt" day rule. Still UNVERIFIED, 1 micro, every safety gate
  unchanged; the Order Flow page lists them as an extra layer.
- D109 (user 2026-11-11): TradingAgents as an ADVISOR for Order Flow. Toggle on the Order Flow page = My Settings key
  `strategy.order_flow_cfg.ta_advisor` (default OFF, validated settings flow; also in OrderFlowCfg + all 9 plan yamls with
  `ta_advisor_blocks: false` and `ta_advisor_lead_min: 60`, both plan-file only). When ON (and the Order Flow button is
  on) the EXISTING bias job (bias/service.run_bias, new `only=` proxy filter → ta_runner.py subprocess JSON; never
  imported in the API process) runs once per session at lead_min before the earliest entry-window start of the Order
  Flow markets (ET, scheduler + injected Clock; today 03:00 − 1 h = 02:00 ET; a proxy already decided today is reused,
  not re-run). Advice per market is stored as audit `order_flow.ta_advice` (code OF_TA_ADVICE: side, confidence, time)
  and shown on the Order Flow page with an "advisory" label (bias/of_advisor.py). Semantics: an opposite-side
  ORDER_FLOW signal gets audit `order_flow.ta_disagrees` + a `ta_advice` annotation; it is skipped OF_TA_DISAGREES only
  when `ta_advisor_blocks` is true AND the AI-accuracy ledger is proven (bias/ledger.proven at
  strategy.ai_gate_min_accuracy — advisory until proven). Failure / no key / unknown rating = no advice, never a block
  (warn notice). Also: Order Flow page step-by-step TradingView guide (download /api/pine/orderflow, Pine Editor → Save
  → Add to chart on MNQ1!/MGC1! 1m, Volume footprint listed on TradingView Plus+ (request.footprint real delta on Plus NOT verified: check delta_source real vs est) else delta_source=est, CME real-time data,
  alert "Any alert() function call", Webhook URL from the Connections tunnel, message {{alert message}}, open-ended
  expiry note, one alert per symbol); the webhook secret is never printed there (Connections page only).
- D110 (user 2026-11-11, "AMT+ Order flow button"; docs/results/session18/order_flow/AMT_PLUS_RULES.md — a prop-firm
  trader who trades Lucid): Strategy-page button "AMT+ Order Flow" = My Settings key `strategy.order_flow_cfg.amt.enabled`
  (default OFF; turning it on also turns `strategy.order_flow` on; `amt.balance_mode` skip|edges also editable). Plan
  file `strategy.order_flow_cfg.amt` (AmtCfg, all 9 yamls): balance_mode skip, level_filter on, levels [ETH_VWAP,
  PRIOR_VAH, PRIOR_VAL, PRIOR_POC, LVN, DELTA_OUTLIER, PRIOR_HIGH, PRIOR_LOW], target_to_level on, target_max_rr 3.0
  (validator 1.5–3.0 and ≥ rr_min: TP ≤ 3R pillar). Top-down, checked BEFORE the AR layers ("order flow LAST"):
  engine/order_flow.check_amt — CONTEXT (alert `context` ACCEPT_ABOVE → longs only, ACCEPT_BELOW → shorts only,
  BALANCE → skip, or with `edges` only LONG at PRIOR_VAL / SHORT at PRIOR_VAH; codes OF_AMT_NO_CONTEXT /
  OF_AMT_COUNTER_CONTEXT / OF_AMT_BALANCE) → LOCATION (`key_level_type` must be an allowed key level, OF_AMT_NO_LEVEL);
  `amt_target` uses the alert's `target_level` (nearest key level beyond entry) as TP when it gives rr_min…target_max_rr,
  else the normal 2R. Pine (Paytience_OrderFlow.pine) now sends prev_rth_vah/val/poc, eth_vwap (anchored 18:00 ET),
  context (acceptance = ≥ accPct 70% of the first accN 30 one-minute closes of each session — Asia 18:00 / London 03:00
  / RTH 09:30 — above / below the prior RTH value area; holds until the next session's read), ctx_session,
  key_level_type (within lvlTicks 8 ticks of the signal bar; LVN = prior RTH rows ≤ 30% of the POC row; DELTA_OUTLIER =
  bars with |delta| ≥ 3× average this Globex day) and target_level. Shown on the Strategy page (card + layer list), the
  Strategy gates list (AMT_CONTEXT / AMT_LOCATION on the Order Flow card) and the Order Flow page ("First layer").
  UNVERIFIED (no real order-flow data; the trader's 43% win / 3.5 avg-win-loss claims are not ours); only removes trades
  or picks a TP inside the R window; 1 micro; every Order Flow and Lucid gate unchanged. Not implemented (no data):
  gamma exposure, Bookmap / heat-map liquidity, weekly TPO, hold-vs-scalp by payout distance.
- D111 (user 2026-11-11, "create final strategy from this or add it as a separate type of order flow trading toggle";
  docs/results/session18/order_flow/ICEBERG_ATR_RULES.md — Scott / Chart Fanatics): a SEPARATE Order Flow TYPE, plan
  file `strategy.order_flow_cfg.zone_atr` (ZoneAtrCfg, 9 yamls; default OFF). Toggles: Order Flow page (on/off +
  POSITION / REVERSION selector) and a Strategy-page card "Order Flow · ATR zones" (also turns Order Flow on); My
  Settings keys zone_atr.enabled / modes / a_plus_only / dead_zone_filter / last_minutes_filter / price_change_confirm /
  tick_filter. The event is an iceberg PROXY (no MBO data): Pine (kind ZONE) marks a footprint absorption / large-volume
  bar (volume ≥ 2.5× average or heavy delta) as the event zone (bar range) and sends zone_signal EVENT / POSITION /
  REVERSION with event_zone_hi/lo, event_kind, event_time, event_size, atr5 (Wilder ATR(14) of the last closed 5m bar),
  rev_level, prior_event_hi/lo, rvol (proxy: 5-bar volume vs ~5 sessions), range5_atr, tick (optional NYSE TICK input).
  engine/zone_atr.py (pure): check_zone codes OF_ZONE_NOT_ENTRY / MODE_OFF / NO_EVENT / EVENT_SMALL (MNQ 150, MGC 150) /
  LAST_MINUTES (last 10 min before 16:00) / DEAD_ZONE (11:15–13:30 ET needs rvol ≥ 1.5) / NOT_PROVEN (POSITION entry ≥
  115% ATR outside the zone) / REV_LEVEL / NO_PRICE_CHANGE (5-min range ≥ 0.70 ATR) / PROGRAM_DAY (|TICK| ≥ 1000 against
  the fade; off without TICK) / NOT_A_PLUS; plan_zone: POSITION stop back through the zone + 115% ATR, TP rr (2R; AMT
  level target when on); REVERSION target = zone edge, stop at the next ATR line (A+: also outside the prior event), TP
  capped at 3R — the rr_min 1.5 floor (D49) stays, so 1-ATR reversions (1R) skip RR_BELOW_MIN and only 2/3-ATR levels
  trade. max_risk_ticks 400 for the wide ATR stop; still 1 micro and every Lucid risk / DLL / MLL check. Trail: a new
  same-direction EVENT ratchets `zone_trail_stop` to its 115%-ATR line (never breakeven), enforced at bar close
  (OF_ZONE_TRAIL exit; the broker stop stays as the protective stop); an opposite EVENT exits (OF_ZONE_OPPOSING_EVENT).
  `exclusive` (default false) makes AR-type alerts skip OF_ZONE_EXCLUSIVE. Strategy gates: ZONE_EVENT / ZONE_TIME /
  ZONE_SETUP on the Order Flow card. UNVERIFIED. Not implemented (no data): real iceberg/stop events (MBO), GEX / hero,
  heat-map liquidity, partial scalps around the runner.

- D112 (user 2026-11-11, "make all strategies take advantage that I have CME real time data"): data plumbing only, no strategy
  logic change. Heartbeat may carry `data_feed` (Pine timenow vs time_close) and price.up_volume/down_volume/delta (absent =
  tolerated; Bridge sends data_feed + real volume, the Order Flow script keeps its own real delta). Backend computes bar-close lag
  vs the injected Clock (`monitor/feed.py: bar_lag_s/data_feed_status`, config `webhook.realtime_max_lag_s` default 90 s);
  DELAYED → controller blocks NEW entries for all strategies (`FEED_DELAYED`) + safety banner + notify; flatten rules unchanged.
  UI: "CME real-time data: OK / DELAYED / unknown" on Connections; Strategy page note. Latest real delta kept on SymbolState.
- D113 (user 2026-11-11): BigBeluga MSO card removed from the Connections page (INDICATORS empty; empty section hidden). Tunnel test now hints "try https://…" when the URL has no scheme.
- D119 (audit 2026-11-11): in-app update root cause — the update .bat inherited the app's cwd (`_internal\backend`), so cmd.exe itself held `_internal` open and every swap failed → restore. Fixes: Popen cwd = updates folder + `cd /d` first line; CREATE_BREAKAWAY_FROM_JOB (fallback without) so killing the app cannot kill the script; new app started with `start "Paytience" /D <app dir>`; rollback also kills ngrok/cloudflared; .bat written in the OEM code page (non-ASCII user paths); uv/pip helpers run with cwd=paytience-data; RestartNotice counts a 5xx as "server gone". Verify on Windows only: breakaway behaviour, OEM path, real swap.
- D115 (user 2026-11-11): per-strategy, per-plan size in every `config/rules/*.yaml` (`strategy.noise_cfg / pm_fade_cfg / ai_bias_cfg / ai_duo_cfg / order_flow_cfg.contracts`, `strategy.max_trade_risk_usd`, size tables). 25K plans = 1 micro for every strategy; NOISE/PM_FADE scale with the plan's drawdown: 50K 2, 100K 3 (high-risk table 4), 150K 5; AI Bias / AI Duo / Order Flow stay at floor(MLL ratio) (2/3/4) because they are UNVERIFIED, plus their own `max_risk_usd` budget (Order Flow + AI Bias: 30% of the MLL; the AI Duo $250 cap unchanged). Order Flow is risk-based: `min(contracts, floor(max_risk_usd / per-contract risk at its own stop))`, 0 → STOP_TOO_WIDE. Every plan has `max_trade_risk_usd` = 50% of the MLL. Never above the plan's firm max, internal max, DLL/MLL worst case, consistency cap, split 50/50 (halves, round down, min 1), hedge lock; `RulesConfig` validators refuse a size < 1 or > firm max micros. Controller: `plan_contracts` (account smaller than the plan → proportionally fewer), `risk_cap` (tightest $ cap), cushion brake for AI Bias / AI Duo / Order Flow. Tests: rule matrix (all plans × stages × strategies) + validators.
- D116 (user 2026-11-11): (a) Qwen "Access to model denied" (HTTP 403) in the Strategy-page backfill / daily AI job. Root cause: TradingAgents ran `qwen3.8-max` / `qwen3.8-flash` (BEST_MODELS) while Vibe-Trading ran a different default (`qwen-plus-latest`) and only the connection test followed `PAYTIENCE_QWEN_BASE_URL`; a workspace key (`sk-ws-…`) not enabled for one of those ids is refused with 403 on exactly that model. Now `connections/registry.py` (`qwen_base_url`, `qwen_model`) is the single source for the connection test, TradingAgents and Vibe-Trading (Connections model fields → `PAYTIENCE_QWEN_QUICK_MODEL` / `PAYTIENCE_QWEN_DEEP_MODEL` → BEST_MODELS; base URL `PAYTIENCE_QWEN_BASE_URL`), and every AI error (backfill job, daily job, notify) names the model(s) that were denied. (b) Lucid rules card showed "Consistency ≤ 4000%": the plan stores 40 (percent) and the card formatted it with `:%`; now "40%". A null DLL reads "none in this plan" (Pro eval, Flex: the amount is a checkout option). (c) The 02:40 / 02:50 / 02:00 ET times are the configured ET values (D34: calendar 02:30, bias 02:40, pre-flight 02:50 before gold's 03:00 window; Order Flow advisor = earliest window start − 60 min); the backend `due()` converts with `to_et`, no conversion bug found — change `schedule.*` in the plan yaml if other times are wanted.
- D121 (2026-11-11, integration): D115 had raised NOISE/PM_FADE size tables (100K 3/4, 150K 5/5). The session-19 refine study
  (docs/results/session19/refine/RESULTS.md) measured 7.5-yr bust 37–46% at those sizes vs ~18% at 100K×2 / 150K×3, so the
  research-verified D63/D64 tables are kept (regular 25K 1 · 50K 2 · 100K 2 · 150K 3; high 1·2·3·4) and the fallback /
  unverified per-plan sizes are capped at the regular table (AI Bias, AI Duo, Order Flow: 100K 2, 150K 3). Hold rule: every
  app-initiated exit waits min_hold_seconds = 7.5 s in all 9 plans (user: ≥ 7 s, also order-block strategies); protective exits never wait.
- D123 (user 2026-11-11): NOISE skips new entries on Mondays (`strategy.noise_cfg.skip_weekdays: [0]` in all 9 plans). Session-19
  refine R6: in-sample PF 1.37→1.44 and held-out win 55.0→59.5 %, PF 1.53→1.72, Pro 25K pass 62→69 %; evidence weak (2024-heavy).
- D122 (user 2026-11-11, "an intelligent dynamic trailing stop loss and cushion level controls on all strategies, make it a
  toggle option"): two new tighten-only controls, per-strategy toggles (NOISE / Afternoon fade / AI only / AI Duo / Order
  Flow), default OFF, UNVERIFIED (no backtest; UI badge). Numbers in every plan yaml (`strategy.dynamic_trail`,
  `strategy.cushion`; DynamicTrailCfg / CushionCfg validators), editable on the Strategy page (My Settings, versioned).
  (1) management/dynamic_trail.py (pure, 100%): from +activate_r (1.0R) the broker stop → breakeven + fee cover, then
  best − max(k × ATR(14) of 5m bars built from the 1m heartbeat bars, distance to the last closed 5m swing low/high ± 1
  tick); k 2.0 until 2R, 1.5 until 3R, 1.0 after, × 0.75 when the ATR is in its lowest 25% of the last 50 values, minus the
  cushion level's k reduction, never below k_floor 0.5; never closer than min_distance_ticks 8 to the market; ratchet only;
  TP untouched; the strategy's own exits (NOISE VWAP/band, flat) stay. Wired in the order manager next to the D85/D82
  moves (OrderManager.bars buffer fed by Controller.on_bar from the webhook heartbeat; protective → no D8 hold; stop-modify
  failure → flatten + pause, §8). Snapshot in trade_state (restart). Order Flow: with its toggle ON, AR-type trades also get
  the D101 `order_flow.trail_stop` (BE after be_after_r, behind the last closed trail_candle_min candle) — the D101 rule
  that was left unwired; zone-type trades keep the already-wired D111 bar-close zone trail. After a restart the bar buffer
  is empty: only breakeven moves until 5m bars build up.
  (2) risk/cushion.py (pure, 100%): cushion = equity incl. open P&L − current MLL, share of the plan's max loss:
  ≥ 75% NORMAL · 50–75% REDUCE (−1 micro, min 1; trail k −0.25) · 25–50% MINIMAL (1 micro, k −0.5, ≤ 1 trade/day →
  CUSHION_MAX_TRADES) · < 25% STOP (CUSHION_STOP, audited `risk.cushion_stop`, blocked for the rest of the session even
  if the cushion recovers; survives a restart). Applied in the controller after the size table / brake / split and before
  pretrade: only ever lowers `fixed`, so the D121 size tables (100K 2 · 150K 3) are unchanged (user 2026-11-11: cushion
  may only reduce size temporarily) and the kill switch, pause floor, DLL, MLL worst case, consistency, hedge lock all still
  run. Dashboard + Accounts show a "CUSHION <level> · x%" chip per account (GET /api/dashboard `cushion`).
  Tests: tests/unit/test_dynamic_trail.py, test_cushion.py, order manager + trade_state cases,
  tests/integration/test_cushion_trail.py (controller, webhook bar feed, dashboard, settings validation);
  frontend TrailCushionCard.test.tsx.
- D124 (user 2026-11-11): Neon Gold style is the default UI (frontend/src/style-switch.ts); ?style=classic shows the previous look.
- D125 (user 2026-11-12 "bust numbers wrong"): Strategy presets Pro 100K / 150K low risk re-based on the session-19 study (7.5 yr, NOISE preset C + Mondays off): 100K = 2 micros (brake 1 under $900, fade OFF), 150K = 3 micros; both pass 83% / bust 15% (held-out last 12 mo 78/22). The old 100K card (3 micros + fade, 63/22) was optimistic.
- D126 (user 2026-11-12): preset pass/bust shown as shares of finished evaluations so they add up to 100 (25K 64/36, 100K 85/15, 150K 85/15; raw had 1–2% still open at the 400-session cap).
- D127 (user 2026-11-12): Strategy-page toggle "NOISE contract size": As configured (default, how it is: Regular/High table) or Suggested = session-19 lowest-bust sizes 25K 1 · 50K 1 · 100K 2 · 150K 3 (strategy.suggested_size + size_table_suggested in the 8 Pro/Flex plans; Daily has no size table). Only NOISE/PM_FADE size; every safety check unchanged.
- D128 (user 2026-11-12, session-20 bug list B3/B4/I6): (B3) the order manager reads the minimum hold, runner trail and early-exit limit LIVE from the RulesHolder (`OrderManager.holder`), so a Risk-page edit of `behavior.min_hold_seconds` applies to the next exit check without a restart. (B4) `behavior.min_hold_seconds` validator floor 6.5 s → 7.0 s (user rule ≥ 7 s; plans stay at 7.5 s). (I6) CONSISTENCY_DAY_STOP, DLL_LIMIT and FEED_LOST are listed in `management/exits.PROTECTIVE` (they already never waited; now the D8 list is complete in one place).
- D129 (user 2026-11-12, B5): household hedge lock also counts orders IN FLIGHT: every trade the order manager tracks (unfilled, working or open, any account) plus persisted trades opened in the last `reliability.hedge_inflight_s` seconds (default 120, 10–900) that are not closed (covers a restart before recovery). CrossTrade polling lag can no longer let an opposite-side signal of another strategy/account through. Tighten-only (`Controller.inflight_positions`; tests/integration/test_hedge_inflight.py).
- D130 (user 2026-11-12, B6): updater rollback hardened. The .bat restore retries Paytience.exe and _internal up to 20 times 1 s apart (like the forward move), checks each part really came back, logs every try, and says "NOT fully restored — copy the backup back by hand" if it gives up. expected-commit.txt is deleted on the .bat :fail/:restore path, on every failed install/launch in the API, and by `on_healthy_start` when it is stale (the .bat already rolled back, or the file is > 15 min old) — so the old app never shows a false "Update check failed" banner. A fresh expected commit is still checked (D97). Windows-only behaviour; verified by script-text tests only.
- D131 (user 2026-11-12, B1): the dead Live-Readiness item `indicator_parity` (`parity_sessions_passed` ≥ 20, never written since LunqFX/MSO left in D105/D91) is replaced by the toggle `live.readiness_check` (Risk page → Live trading; AppSetting, audit-logged `live.readiness_check` from/to). "paper_sessions" (DEFAULT): item `paper_sessions` needs ≥ 20 clean completed paper sessions of the strategies that are ON — a CME session counts when it is over, at least one closed PAPER trade of an active strategy was opened in it, and no error banner (error notification; an order rejection always raises one) was raised in it (pure `risk/live_gate.clean_paper_sessions`, data from trades + signals + notifications, last 400 days; progress n/20 shown). "off": ONLY that item is skipped and labelled SKIPPED; PAYTIENCE_ALLOW_LIVE, the Settings toggle with the typed "I ACCEPT LIVE RISK", broker read-back/connection, VERIFY, pre-flight and rules-loaded still gate live. Unknown stored values count as "paper_sessions" (fails closed).
- D132 (user 2026-11-12, B2 + I3 + extra request): (1) NOISE preset-C profit lock ON in all 9 plans (`noise_cfg.profit_lock_trigger_pts: 100, profit_lock_pts: 10`) — the session-19 numbers and the D123 Monday evidence were measured WITH it; before, the plans ran without it (shipped-config backtest: that combination 25K pass/bust 58/42 vs 72/28). (2) PM_FADE respects `noise_cfg.skip_weekdays` (no fade on Mondays): fade skipping Mondays beat fade on Mondays in IS, J and 7.5 yr on every size. (3) Strategy-page toggle "Afternoon fade during evaluations" `strategy.pm_fade_cfg.eval_off`, DEFAULT ON = EVAL-stage accounts skip PM_FADE (`FADE_OFF_IN_EVAL`), FUNDED/LIVE keep it: 25K 7.5 yr 72/28 fade off vs 68/32 fade on (IS 75/25 vs 66/34; J alone favours the fade 72/28 vs 67/33, within J noise); the fade still adds net profit, so funded keeps it. (4) Strategy-page toggle "NOISE profit-lock trigger" `strategy.noise_lock_alt` (default OFF = 100 pt; ON = `noise_cfg.profit_lock_trigger_alt_pts` 80 pt, labelled "experimental, likely chance": session19/more 6a J PF 1.89, 25K pass 76 vs 66, IS-neutral); the lock distance stays entry +10 pt; validated (alt needs the lock and must exceed it), versioned + audit-logged via My Settings. Classic preset clears the alt trigger with the lock. Results: docs/results/session19/shipped_config.md (reproduces session-19 R6 and §4 exactly).
- D133 (user 2026-11-12, I1): Evaluation-Mode size toggle `strategy.eval_size_s19`, DEFAULT ON = every eval-table row (Regular and High-risk) capped by `strategy.eval_size_caps` (plans: 100K ≤ 2 micros → no growth, 150K ≤ 3): session 19, Mondays off, 7.5 yr: 150K×3 83/15 vs ×4 75/24; 100K×2 83/15 vs ×3 69/31, ×4 58/42. OFF = the tables as written (150K 4, 100K grows to 4). Pure `config.capped_eval_table` only ever lowers sizes (brake/taper kept consistent); EVAL + Evaluation Mode only; Strategy page shows the sizes actually traded.
- D134 (user 2026-11-12, I2): two session-19 strategy presets — "Pro 25K session 19" (NOISE + preset-C lock + Mondays off, fade OFF, 1 micro; pass 72 % / bust 28 %, held-out 67/33) and "Pro 50K session 19" (same, 2 micros with the plan's 50 % brake to 1; 70/30, held-out 65/35; warning: 1 micro on 50K 93/7). "Pro 25K classic" is marked `superseded: true` (badge on the Strategy page) and stays selectable. Shown pass + bust add up to 100 (D126).
- D135 (user 2026-11-12, B7): Strategy cards and the Dashboard income projection re-based on the session-19 shipped config. NOISE card: 7.5 yr 935 trades, win 50.1 %, PF 1.49, +$24.86/trade, 2.4 trades/wk, Pro 25K pass 72 % / bust 28 % (held-out last 12 mo win 59.5 %, PF 1.72, 67/33); stop text fixed ($250 per micro, not 1 %). MAIN card (NOISE + fade, Mondays off): 1,535 trades, 52.9 %, PF 1.38, +$18.54, 68/32 (held-out 72/28). Size-profile notes show session-19 eval pass/bust (sum 100) instead of the old income guesses. Income projection stream `backend/app/backtest/data/main_strategy_s19.csv` (NOISE preset C + Mondays off + causal fade, Mondays off; 2019-05 → 2026-11; built by docs/results/session19/refine/build_income_csv.py; old session-14 / hindsight files kept), notice re-dated 2026-11-12 with "profit lock, Mondays off" in the basis text. Pro 25K 5 accounts mean year $7,090 (was $4,409).
- D136 (user 2026-11-12, B8): UI text fixes — payout cadence shown in words (`next_payout.frequency_label`: "every 10 trading days", never `every_n_sessions`); one money format `frontend/src/lib/money.ts` (whole dollars without cents, otherwise 2 decimals: "$437.50", "-$12.30") on the Dashboard and its extras; a plan without an eval consistency rule says "No consistency rule in this plan's evaluation." (was "Eval largest day ≤ none of the target"); the clock check before pre-flight reads "unknown — not measured yet: run pre-flight" (the server does measure it, D99); an account that never traded shows "No trades yet" (dashboard `never_traded`) instead of "Last trade 0d ago".
- D137 (user 2026-11-13: "All my drawdown will be EOD. Modify everything for EOD toggle and build."): (1) Strategy-page toggle `strategy.eod_closed_balance` (DEFAULT OFF = unchanged: kill switch / MLL-breach watchdog looks at balance + open P&L). ON = for accounts whose drawdown is EOD the watchdog (`automation/controller._monitor`) looks at the CLOSED balance only (pure `risk/eod_balance.watched_equity`, 100 % covered); intraday-drawdown accounts and stages are unaffected. Everything else is unchanged: the $250 broker stop, DLL flatten, consistency day stop, pre-trade room check (`risk/checks.py`), hedge lock, `update_mll`. Shown with a gold VERIFY badge: VERIFY with Lucid that an open loss touching the floor does not breach an EOD account. Versioned + audit-logged via My Settings; `api/strategy_gates.py` KILL row says which mode is active. (2) Eval odds follow the toggle: the hard-coded session-19 pass / bust figures are removed from the UI; `config/eval_odds.yaml` (plan x size table `regular|suggested|high|regular_fade_on` x `eod_on|eod_off` x eras `all|is|j`, source docs/results/session21/eod_toggle/RESULTS.md) is read by `backend/app/eval_odds.py` (pydantic, cached; missing file / entry or a `study` starting with PLACEHOLDER = "not measured yet"). Strategy cards, presets (`odds_plan` + `odds_table` in config/strategy_presets.yaml replace `pass_pct`/`bust_pct`; raw pass/bust, so the D126 pass + bust = 100 normalisation no longer applies), Strategy-page toggle notes, size-profile notes and the Risk-page Evaluation Mode panel all show the API numbers for the ACTIVE plan, current size table and current toggle ("pass 70% / bust 30% · last 12 mo 55/45 · EOD toggle OFF").
- D137 results + fixes (session 21, 2026-11-13): realistic account sim (docs/results/session21/eod_toggle/RESULTS.md: kill switch $50, pre-trade room check, size-table brake, D57 stop shrink, stuck = 0.6 x room below the 0.2 % min stop at today's price ~$112/micro; NOISE shipped eval config, 2021-10..2026-10). The toggle changes 0 pt in every cell: room check + D57 shrink keep losses away from the kill line, so busts are accounts STUCK too close to the floor to trade. Regular table pass/bust 5 yr | last 12 mo: Pro 25K 60/40 | 40/60, 50K 66/34 | 57/43, 100K 78/18 | 68/30, 150K 79/14 | 71/6, Daily 25K 54/46 | 39/61 (session-19 closed-trade figures were 72/28 etc.). config/eval_odds.yaml = that file. Fix: backend/app/backtest/data/main_strategy_s19.csv (D135 income stream) was never committed (gitignored folder) — rebuilt from session19/refine streams_noise_R6 + streams_fade_F0 minus Mondays (1,535 trades, $28,452, = D135) and force-added.
- D137 rule confirmation (user 2026-11-13): LucidPro + LucidFlex funded = EOD trailing, LucidDaily funded = intraday (plan files already matched; Daily VERIFY cleared, LUCID_RULES.md line corrected). On EOD accounts an open loss touching the floor does not breach by itself (the session-end balance does) → the EOD-toggle VERIFY note is replaced by that rule; toggle stays default OFF (session-21 sim: 0 pt difference).
- D114 / D117 / D118 / D120 (I9, session 20: entries were missing here; reconstructed from the commits 4aa0712, 3748a1f, 1fdfe64, 324ce29 and the code comments — no behaviour change): D114 (2026-11-11) ngrok WinError 193 fix — a damaged/partial ngrok.exe is re-downloaded with an atomic write, a blocked download falls back to the user's own ngrok, and the real error is shown (token never shown) (`app/tunnel.py`, `connections/testers.py`). D117 (2026-11-11) "refined finish" UI layer `frontend/src/finish.css` (same navy/blue/gold identity and layout, bundled fonts, motion off under prefers-reduced-motion). D118 (2026-11-11) in-app update root cause — tunnel tools run from their own folder (not inside `_internal`), the updater kills ngrok/cloudflared and retries the `_internal` move. D120 (2026-11-11) BigBeluga MSO removed from UI, Pine and webhook (MSO alerts ignored with code MSO_REMOVED; `indicators.mso.enabled` dormant).
- D138 (user 2026-11-13, lucidtrading.com LucidPro plan cards + "Pro eval does have consistency rule ... integrate into all strategies" + "Make it 38% then stops"): (1) LucidPro EVAL consistency 40 % (`purchase.consistency_pct`, `eval.consistency_max_day_pct` 40 in the 4 Pro plans) flows through the existing EVAL consistency guard for every strategy (cap 40 % of target, N6 live flatten for fixed-size strategies). `eval.min_profitable_days` unchanged (40 % already forces >= 3 profitable days); the card's "One Day Pass Eval" conflicts -> VERIFY. (2) Pro 25K eval DLL 600 (was none). (3) `internal.consistency_day_stop_buffer_pct` 5 -> 2 in all 9 plan files + generator: consistency day stop = 38 % of the target (EVAL and funded): 25K $475.00, 50K $1,140, 100K $2,280, 150K $3,420 (cap 40 %: $500/$1,200/$2,400/$3,600). (4) LucidScale DLL: `dll_scale_above_lock_pct: 60` in eval + funded of the Pro plans (VERIFY interpretation: 60 % of peak EOD profit once the MLL has locked), pure `risk/lucid_scale.effective_dll`, used by `automation/state.dll_for` (pre-trade checks, split budget, DLL flatten, dashboard); `StageRules.dll_scale_pct`. (5) Pro funded `payout.min_profitable_days: 3` (VERIFY: 3 profitable days per payout cycle; existing PayoutRules logic, no min day profit). UI: Risk page firm-rules card shows the LucidScale row + VERIFY badge; Dashboard shows the effective DLL.
- D139 (user 2026-11-13, session 22: "Correct never do any type of hedging, that breaks the rules"): a NOISE (or any strategy) reversal on an account whose previous trade is still open or waiting for its exit fill is SKIPPED (POSITION_OPEN on that account, HEDGE_LOCK household-wide incl. in-flight trades). This is required behaviour, not a bug (review finding F2 closed): never enter the opposite side before the old position is confirmed flat; never weaken POSITION_OPEN / HEDGE_LOCK / inflight_positions to catch a reversal.
- D140 (user 2026-11-13, session 22: "make it a legit web server with a domain"; no preference on hosting/domain/access → recommended defaults): `docker-compose.prod.yml` + `docker/Caddyfile` + `deploy/setup.sh` + `deploy/backup.sh` + docs/DEPLOY.md. Caddy is the only public service (80/443, automatic Let's Encrypt HTTPS for PAYTIENCE_DOMAIN, HSTS); everything except `POST /api/webhook/tradingview` needs the Caddy edge login (bcrypt) and then the Paytience login; API/worker/Redis have no published ports. Image runs uvicorn with --proxy-headers, trusting X-Forwarded-For only from PAYTIENCE_FORWARDED_ALLOW_IPS (default 127.0.0.1; prod "*" because only Caddy reaches the API) so login/webhook rate limits see the real client IP. Session cookies Secure + SameSite=Strict (PAYTIENCE_COOKIE_SECURE). PAYTIENCE_PUBLIC_URL (= https://domain) → tunnel mode "server": webhook URL shown + mandatory "public HTTPS URL" OK without ngrok. PAPER by default (PAYTIENCE_ALLOW_LIVE false), daily SQLite backup (14 kept). Plan from PAYTIENCE_PLAN (default lucid_flex_25k = desktop default). VERIFY with Lucid: trading from a cloud server (VPS) allowed? Only ONE Paytience (PC or server) may trade the same accounts. User buys the domain + server; nothing bought by the agent.
- D141 (user 2026-11-14): (1) the EOD-vs-intraday trailing results (docs/results/session22/eod_vs_intraday) are in the app: config/eval_odds.yaml `drawdown_types` (generated from results.json; EOD side equals the shown odds, test-enforced) → eval_odds.drawdown_compare → the Strategy-page EOD card shows this plan's EOD vs intraday pass/bust + an "All plans" table. (2) Header pill "Intraday" (static style label) renamed per user to "Live trade" and made truthful: "Live trade · ON/OFF" from /api/live (ON only when every live gate is green), links to the Risk page Live trading panel (#live-trading). Never a bare "Live trade" next to PAPER. Lower-risk suffix kept. (3) Pick-one cards say "✓ IN USE" / "USE THIS" (session 22).
- D142 (user 2026-11-14: "MIRROR HIS STRATEGY EXACTLY ... CALL IT JJ F.P.T STRAT ON CARD, INSTALL ON PAYTIENCE" + "USE TRANSCRIPT, DON'T MODEL AFTER ANYTHING ALREADY BUILT"): new strategy button **JJ F.P.T STRAT** (`strategy.jj_fpt`, default OFF, UNVERIFIED) = JJ's Fair Pricing Theory built ONLY from his four videos — rule sheet docs/JJ_FPT_RULES.md (33 rules, each cited by video + time; V2 wins conflicts as the newest). Pure engine `engine/jj_fpt.py` replays each session from its open on every 1-minute close (live = backtest): fair = session open (pre-news price on 08:30 red-folder days; the 09:30 open if it continues away), continuation in the first 5 min (opening-candle colour breaking the previous candle; HTF = reverse of the last 12 h; no wick rejection; body > 25 → 50/76), reversion min 5–90 toward fair on break of structure (close beyond the last 3-bar swing) or displacement (body > previous opposite-colour body, close beyond its wick), room ≥ 30 → 25/38, 15–30 → 12.5/19, < 15 none; fair moves to the last consolidation on a break away ≥ 25 pt; BOS only after 2 losses, session done after 3 (count restarts when fair moves). Sessions: NY 09:30 + 08:30 news (on), NY PM / 6 PM / Asia (off: app is intraday-only). Controller: size = 25% of the account's drawdown at the same $ for every stop (`contracts_for`), ONE free account per trade (no copy trading), funded/live = break-of-structure entries only (JJ_FUNDED_BOS_ONLY). JJ's own G1 window; Lucid news blackout, DLL, MLL, consistency, hedge lock, 1 position per account and all live gates unchanged. Brackets only (no rebuild after fill: strategy mode).
- D143 (user 2026-11-16: "make JJ F.P.T STRAT fit Lucid's rules for Pro 25K/50K/100K/150K EOD, EVAL + FUNDED"): sizing/compliance only, JJ's entry rules untouched. Per-trade risk = min(25% × MLL, DLL left × `jj_fpt_cfg.dll_use_pct` (0.9) / `stop_after_losses` (3), (equity − MLL − kill distance) / 3, `strategy.max_trade_risk_usd`, consistency day stop / 3) — pure `engine/jj_fpt.trade_risk_usd`, used by the controller and the card's SIZE row (shows $/trade, micros at 25 / 12.5 pt and max losses for the active plan). Firm max micros + internal max still cap (tested); JJ stays a fixed-size strategy (N6 live day-stop flatten, no TP fit); JJ news gate uses the wider of the EVAL / FUNDED news windows (tighten-only). `jj_fpt: false` + `jj_fpt_cfg` added in place to the four lucid_pro yamls. Fit table: docs/JJ_FPT_RULES.md "Lucid Pro fit" (25K $158.33 → 3 micros at 25 pt; 50K $360 → 6; 100K $540 → 10; 150K $810 → 15).
- D144 (user 2026-11-16): new strategy button **GALA PRICE ACTION** (`strategy.gala_pa`, default OFF, UNVERIFIED) built ONLY from docs/GALA_RULES.md: pure `engine/gala_pa.py` (hourly RTH trend + body-pivot levels, overnight = one candle; 5-min break-and-retest / bounce / rejection; stop 1 tick past the wick, 2R; E1 2 attempts per setup, E2 3 trades/day, E3 one winner ends the day; 60-min time exit). Lucid Pro 25K–150K EOD fit as D143 with divisor = E2 (3); sizing helper moved to neutral `engine/lucid_fit.py` (JJ unchanged). One free account per trade. Single 2R bracket (D4/D5 trim + stop move = follow-up). `gala_pa: false` + `gala_pa_cfg` added in place to the four lucid_pro yamls. Built / not-built list and fit table: docs/GALA_RULES.md "Implementation notes".
- D146 (user 2026-11-16): new strategy button **CONTI ORB** (`strategy.conti_orb`, default OFF, UNVERIFIED) from docs/CONTI_RULES.md part B only: pure `engine/conti_orb.py` (09:30–10:00 range, LONG on a 1-minute close above the high, stop = range low, 1R (or 2R), flat 15:30). Same-dollar Lucid fit (D143 approach, divisor 1 = one trade a day) via `engine/lucid_fit.py`; generic controller `fit_cfg` table for the rule-sheet strategies. Overnight anomaly and post-earnings drift are NOT built (they break the flat / futures-intraday rules). Table: docs/CONTI_RULES.md.
- D147 (user 2026-11-16): new strategy button **CONTI VWAP** (`strategy.conti_vwap`, default OFF, UNVERIFIED) from docs/CONTI_RULES.md part C only: pure `engine/conti_vwap.py` (09:30-anchored volume-weighted VWAP from the app's bar volume; 1-minute close above = long, below = short; exit on a close back through; 25 pt emergency stop and 15:30 flat are flagged gaps). Lucid fit divisor = max_losses_per_day 3 (gap). Reversals still wait for flat (D139). Table: docs/CONTI_RULES.md.
- D145 (user 2026-11-16): new strategy button **OKALA 8020** (`strategy.okala_8020`, default OFF, UNVERIFIED) from docs/OKALA_8020_RULES.md only: pure `engine/okala_8020.py` (xx20/xx80 levels, 10-min structure, 3-min entry bars — the 200 s chart is impossible from 1-minute data, flagged; level reaction, fork / reverse fork, cross-section with H-pattern confluence, repair magnets; 10 pt stop, TP1 15, break even + 1, runner). Lucid fit divisor 3 (gap). **ADD-TO-WINNERS EXCEPTION (user-approved):** OKALA 8020 ONLY may add to its own open position — same direction, stop at break even, inside the same per-trade risk cap, ≤ max_adds (2), every Lucid check on every add (`risk/add_to_winners.py`; codes OKALA_ADD_OPPOSITE / _NOT_AT_BE / _CAP / OKALA_MAX_ADDS). All other strategies keep max 1 position per account; hedge lock and D139 unchanged. CLAUDE.md non-negotiable 7 names the exception.
- D148 (user 2026-11-16): new strategy button **BRUNI STRUCTURE** (`strategy.bruni_structure`, default OFF, UNVERIFIED) from docs/BRUNI_RULES.md only: pure `engine/bruni_structure.py` (15-min actual / peripheral structure from body breakouts, directional potential by value area (or 75% fib), triple-print zones, wick-gap filter OFF until measured, fixed 2R). The entry trigger is not in the video: the built trigger (back in the zone) is a flagged gap. Risk overlays OFF by default, tighten-only, BRUNI only (`risk/bruni_overlays.py`): autocorrelation sizing, regime flip (stored in-sample table), drawdown shield (one account per week). No Kelly on prop accounts, no VAM. New York session only. Lucid fit divisor 3.
- D149 (user 2026-11-16): new strategy button **CANDACE ICT SCALP** (`strategy.candace_ict`, default OFF, UNVERIFIED) from docs/CANDACE_ICT_RULES.md only: pure `engine/candace_ict.py` (liquidity pools incl. equal highs / lows and 1-hour FVG, sweep, IFVG by a displacing body close, retrace entry, premium / discount 50%, stop past the sweep with max NY 40 / London 25 pt, ≥ 1:2 to the nearest pool, RTH-gap levels, grades A+ / B / C → tighten-only size via `engine/lucid_fit.grade_contracts`). NY 09:00–10:00 on, London off (untestable with RTH-only history). Single bracket (partial + 25% break-even not built). Lucid fit divisor 3.
- D150 (user 2026-11-16): new Order Flow option **ORDER FLOW · AUCTION (IMRE)** (card `order_flow_auction`, setting `strategy.order_flow_cfg.auction.enabled`, default OFF, turns Order Flow on with it, UNVERIFIED) from docs/IMRE_AMT_RULES.md only: pure `engine/auction_imre.py` (daily one-time-framing regime, prior cash-session volume profile, estimated-delta big bubbles, failed auctions in balance (V-shape + slower micro-range plans A/B), micro-range breakouts in imbalance (plans A/B), stop 2 ticks past the absorbing side, ≥ 1:1.5 to the first target, partial + stop to entry via the two-leg bracket). Own mode `ORDER_FLOW_AUCTION`, Lucid fit divisor 3, plans A/B split the same budget. Delta is estimated (no stored footprint delta); DOM / heatmap not available.
- D151 (user 2026-11-17): **TradingAgents ADVISOR** in front of the D142-D150 strategies (JJ F.P.T, GALA PA, CONTI ORB, CONTI VWAP, OKALA 8020, BRUNI STRUCTURE, CANDACE ICT, ORDER FLOW · AUCTION). Their entry rules are unchanged. Pure `bias/advisor.advisor_verdict(call, side, ledger_stats, params)` → AGREE / DISAGREE / NEUTRAL / NO_CALL; one hook `strategy_service.advise` inside `_new_signal` (only these modes, `config.ADVISED_MODES`) reads today's STORED BiasDecision + the AI ledger (no network, no LLM, no new key) and records `features.advisor` {verdict, prob_up, label, ledger_proven, mode, blocks} + audit `signal.advisor`. Config `strategy.advisor`: mode OFF | ADVISORY (default: record + show) | GATE (a DISAGREE → SKIP `ADVISOR_DISAGREE`, only while the ledger is PROVEN at `ai_gate_min_accuracy` (≥ 30 calls, Wilson LB, Brier < 0.25); unproven GATE = ADVISORY); `skip_strategies` opt-out list (validated). NO_CALL / NEUTRAL never block; tighten-only (PASS → SKIP only, never creates or enlarges a trade; an existing SKIP keeps its own code). NOISE keeps its own D77 gate. UI: advisor badge on the eight strategy cards and signal rows, mode control + "TradingAgents key not connected: no call today" note on the Strategy page. VERIFY: DISAGREE uses the combined call direction (not only "both tools strongly agree" like D77 may_block).
- D152 (user 2026-11-20, "build the transcript's take half off at 2R, then move the stop up candle by candle"): **GALA PRICE ACTION D4/D5 built** (docs/GALA_RULES.md "Built later"). 2+ micros: leg A = ceil(n/2) at the 2R target, leg B (runner) to a far target `runner_target_r` 4R ([GAP]); after the trim the runner stop moves at every 5-minute close to the last closed 5-minute candle's open — ratchet only, ≥ 1 tick behind the price, until the stop is above entry (`runner_trail_after_entry` [GAP], default OFF = stop moving then). Same 60-min time exit; 1 micro = whole position at 2R (unchanged). Pure `engine/gala_pa._follow_runner` (GalaSignal.runner, RunnerPath); `strategy_service.run_gala_pa` returns `StrategyOutput.stop_moves` (re-sent every minute while the runner is open) → `api/webhook` → `Controller.strategy_stop_move` → `OrderManager.runner_stop` (only after leg A FILLED, no automatic break-even: plan.breakeven_price None). `trim_at_target` default ON inside GALA (GALA itself stays default OFF); both switches in My Settings. Nothing else in GALA, sizing or any Lucid / safety check changed. Not back-tested (GALA ~6 trades / 2 yr). Same session: counting study docs/results/new_strategies/gala_funnel/RESULTS.md (what blocks GALA: the chosen level is a median 262 pt from the open and is reached by 10:35 on 25% of setup days; of 27 valid entry candles in 2 yr, 21 close after the 10:35 window end; `use_open_level` has no effect on the day-open setup choice — strict `>`/`<` in choose_setup vs the level at exactly the open; not changed, user decision).
- D153 (user 2026-11-20, "ending the trading window later adds trades — do this"; standing rule from the same day: "don't implement if it cuts that much profit", "always follow Lucid trading rules"): **GALA `window_end` 10:35 → 12:30** (`config.GalaPaCfg`, [GAP] B2 "within about one hour"; window_start 09:35, the 60-min time exit, E1–E3 and every Lucid / safety check unchanged). Study docs/results/new_strategies/gala_trade_more/RESULTS.md (5-year MNQ RTH; IS 2021-10..2023-12, J 2024-01..2026-10; trim ON). 12:30 is the only later end that raises profit in BOTH periods at every size: IS 16 trades, $400 (1 micro) / $1,093 (25K fit) vs baseline 10, $288 / $980; J 31 trades, PF 1.94, $672 / $1,146 vs 10, $212 / $976. Rejected: 11:00 (the IS pick; J 25K fit $658, −33 %) and 15:00 (IS 25K fit $172, −82 %). Caveats: 12:30 was chosen knowing J (not the IS pick); IS has 16 trades; J Pro 25K / 50K eval pass 1.6 / 6.5 % vs 3.4 / 8.9 % (all near 0 — GALA cannot pass an eval at this trade rate), bust 0 % everywhere. Also recorded: NOISE "skip the day after a > 1 % gap" (session 19 item 8b) is NOT built — it cut held-out profit by ~19 % (user).
- D154 (user 2026-11-20, "Do it" — judged on all 5 years): **CANDACE ICT `keep_all_sweeps` ON** (`config.CandaceIctCfg`, `engine/candace_ict.replay_day` + `_advance`/`_Episode`; My Settings toggle `strategy.candace_ict_cfg.keep_all_sweeps`). Every sweep is its own episode followed in parallel (a later sweep no longer replaces a pending setup); episodes keep being followed while a trade is open, an entry on a bar that started with a trade open is not taken (max 1 position), same-bar entries → higher grade then earlier sweep. Study docs/results/new_strategies/candace_keep_sweeps (25K + 50K in the verdict): 5 years at 1 micro 310 trades +$1,844 vs 100 trades +$755; Lucid-fit 5-year 25K −$208 vs −$513, 50K +$802 vs −$118. By the held-out rule it was a REJECT (2024-26 profit lower: 1 micro $814 vs $1,211, 25K −$396 vs −$287, 50K $40 vs $876); the user chose the 5-year view, an explicit exception to the D153 no-profit-cut rule for this change only. Evals 0 % pass / 0 % bust on every plan either way (too few trades to reach a target). OFF reproduces the D149 engine exactly; ON equals the study's V1 exactly (both checked on all 1,266 days). Sizing, grades, stops, targets, the 15-min hold and every Lucid / safety check unchanged.
- D155 (user 2026-11-22): Lucid Pro EVAL consistency confirmed 40 %, with a bought 50 % option → set `eval.consistency_max_day_pct` 50 in My Settings / Risk (now editable, validated 20-100); the day stop follows automatically (50 − 2 buffer = 48 %). Default stays 40 (day stop 38 %).
- D156 (user 2026-11-22, study docs/results/pass_fastest/brake150/RESULTS.md row U1 — the only brake variant whose median days to pass beats 111; REC and U2 not built): **"150K fast pass"** Strategy-page toggle `strategy.fast_pass_150k` (default OFF, My Settings, validated/versioned/audited). Applies ONLY to EVAL-stage accounts whose own size equals `strategy.fast_pass_150k_cfg.account_size` (150,000; the section lives only in `config/rules/lucid_pro_150k.yaml`; other plans omit it → inert). ON: NOISE trades `noise_contracts` 4 micros with a `noise_stop_usd` $100 emergency stop per micro (replaces the eval size table / D133 cap of 3 and the AI ±1; the $100 stop is used only when tighter than the strategy's own stop; the D66 eval day lock still applies); CANDACE ICT trades a fixed `candace_contracts` 3 (replaces its Lucid fit + grade size); once the cushion (equity incl. open P&L − current MLL) is ≤ `brake_cushion_usd` $1,500 both trade `brake_contracts` 2. Pure decision `risk/fast_pass.fast_pass_size` (100 % covered; validator: brake_contracts ≤ both sizes), called from `automation/controller._one`, audit `trade.fast_pass`. Every later check still only shrinks/skips: D87 fast-eval size capped at the fast-pass size, D92 split, D122 cushion, firm/internal max, D57 drawdown shrink, DLL worst case, MLL room + kill distance, consistency cap/day stop (incl. D155), max 1 position, hedge lock, news/flat. OFF = previous behaviour exactly.
- D158 (user 2026-11-22, lucidtrading.com screenshots): CONFIRMED Pro EVAL consistency = 40 % (the 50 % option is NOT confirmed → eval.consistency_max_day_pct stays 40; the editable D155 setting stays but 50 is unverified). Plan-card facts (25K Pro EVAL): profit target $1,250; Daily Loss Limit $600 with an ON/OFF option (the DLL can optionally be REMOVED); On Demand Payouts ON/OFF option; max loss $1,000 EOD; max size 2 mini / 20 micro; one-time fee $116 ($81.20 with coupon), reset fee $81. 150K Pro FUNDED: payout profit target $1,000; max loss $4,500; DLL below initial trail $2,700; LucidScale DLL above initial trail 60 % of peak EOD balance; consistency 40 %; max 10 mini / 100 micro; days to payout 3; scaling plan none; account activation FREE; "One Day Pass Eval" ✓; payouts to live 5. To model in results: (a) On-Demand payouts ON (payout timing), (b) DLL removed (optional; fee unknown) — test both in the within-60-days search and the ten-account study; DLL-off only counts if the removal is a real Lucid option (it is, per the card) and every other rule stays.
- D159 (user 2026-11-22): APPROVED lifting the D133 3-micro eval cap on Pro 150K for the fast-pass switches only (switch default OFF, EVAL only); 25K stays within the 20-micro Lucid max; every Lucid check still shrinks/skips.

- D157 (user 2026-11-22): per-plan **fast pass** switches, all default OFF, EVAL-stage accounts whose own size equals the plan's `account_size` only (FUNDED/LIVE and other sizes untouched; 50K none, keeps BASE). One model `FastPassCfg` (config.py; `FastPass150kCfg` alias kept) + pure `risk/fast_pass.fast_pass_size` / `plan_fast_pass`; yaml blocks `fast_pass_25k_cfg` / `fast_pass_100k_cfg` / `fast_pass_150k_cfg` in lucid_pro_25k/100k/150k.yaml; keys `strategy.fast_pass_25k|100k|150k`; Strategy-page card per plan present in the yaml; audit `trade.fast_pass`. 150K (replaces D156 4/3): NOISE 5 micros @ $100 stop, CANDACE fixed 4, cushion (equity incl. open P&L - MLL) <= $1,500 -> both 2 (study docs/results/pass_fastest/beat109/RESULTS.md row s100|N5|c4|b1500/2). 25K: NOISE 1 @ $75 (no NOISE brake), CANDACE 2, cut to 1 when cushion < $333. 100K: NOISE 2 @ $250 cut to 1 and CANDACE 3 cut to 2 when cushion < $1,000 (study docs/results/pass_fastest/smaller_plans/RESULTS.md). The fast-pass size replaces the eval size table / D133 cap (D159: the 150K 3-micro cap is lifted for fast pass only); every later check (D57 drawdown scale, DLL, MLL room, consistency, hedge, news/flat, firm/internal max) still only shrinks or skips. OFF = unchanged.
- D160 (user 2026-11-22): Order Flow card option **AR Model beside NOISE** (`strategy.order_flow_cfg.ar_side_by_side`, default OFF, editable in My Settings, UNVERIFIED, paper first). ON: AR-Model ORDER_FLOW signals (not the ATR-zone type) use the D144 one-account-per-trade routing (`controller.execute`): only accounts with no open position / trade (NOISE included) are candidates, one account per signal, never copy trading; when none is free the signal waits (sequential). Rule 7 unchanged: never two positions on one account, opposite side stays HEDGE_LOCK. Size = min(its own size, Lucid fit, half of the NOISE fast-pass size when one applies, at least 1 micro) via pure `risk/fast_pass.ar_side_cap` (tighten-only; every Lucid/Paytience check still shrinks or skips). TradingAgents bias runs `strategy.advisor.pre_session_runs_min: [240, 60, 30]` (plan yamls; minutes before the earliest Order Flow entry window, ET) while the option is on: scheduler job `main._ar_pre_session` (only the latest due run, never after the session start) reuses `bias.service.run_bias(refresh=True)` (a failed re-run never replaces the day's good call) and stores one audit row per market and run (`order_flow.ar_bias_run`, code AR_BIAS_RUN: rating, prob_up/prob_down, or NO_CALL "AI key not connected" / "run failed"). ADVISORY only; blocking stays with the D151 advisor GATE on a proven ledger (>= 70 %). Data = ONLINE ESTIMATED delta (OpenBB/Yahoo MNQ=F 1-minute bars; TradingView footprint delta via the user's webhook when present); card text "ESTIMATED delta (online data)" + evidence line (docs/results/new_strategies, session22: no edge on estimated data). No pass/win figures are hard-coded. Known quirk: bias/ledger.parse_label is case-sensitive, so the D109 advisor shows 50 % for title-case ratings; D160 upper-cases first (D109 left as is).
- D161 (user 2026-11-22; rule: add NOTHING that cannot beat the previous pass speed): ONLY the 100K fast pass changes (passfloor/RESULTS.md: median 121 vs 127 d, resets 159 vs 166): NOISE 2 @ $250 (1 below $750), CANDACE 4 (1 below $1,500). It needs a per-strategy cushion, so `FastPassCfg` gained `noise_steps` / `candace_steps` (lists of {cushion_usd, contracts}; smallest applicable step wins; strict < unless brake_inclusive; old single-step fields convert to one step). 150K stays D157 (replacement slower: median 95 vs 86 d) and 25K stays D157 (median equal 56, reset days worse); no day-lock code was added. All Lucid/Paytience checks still shrink/skip; card text has no pass figures.
- D162 (user 2026-11-22; rule: add only what BEATS the previous pass speed, keeps floors >= 70 % on 100K/150K, >= 62 % on 25K/50K, and profit): rows of docs/results/pass_fastest/pass70/RESULTS.md (exact params from results.json; study bands are cushion / MLL fractions, strict <): 150K `N5[2250>2,1500>1] C5[2700>4,1500>1] grow500 dl0.7` (76.4 %, median 82 d vs built 74.3 %/86 d; grow = min(6, 5 + max(0, cushion // 500 - 1)), NOISE only, then the steps cap it; day lock 0.7 applies to NOISE entries only, as in sim150.py, via `fast_pass_day_locked`, result EVAL_DAY_LOCK); 100K `N3@$100 [1000>2] C3 [600>2] dl0.5` (71.4 %, 87 d vs 80.4 %/121 d); 50K NEW switch `strategy.fast_pass_50k` (replaces the earlier config-only 72 %/90 d idea per the coordinator's 62 %-floor update): `N2@$75 [667>1] C4 [1000>3] dl0.5 lock80` (66.3 %, 62 d vs BASE 68.8 %/92 d, profit $39.1K); the NOISE lock trigger 80 pt is applied per account via `FastPassCfg.noise_lock_trigger_pts` (`fast_pass_lock`), the global `noise_lock_alt` default is untouched; 25K unchanged. EVAL + own size only, default OFF; D159 cap lift for fast-pass only; every Lucid/Paytience check still shrinks/skips. Card text cites pass70/RESULTS.md, no pass figures.
- D163 (user 2026-11-22, docs/results/pass_fastest/final_search/RESULTS.md): 150K fast pass CANDACE grows +1 micro per $1,500 of cushion beyond the first, max 6 (`FastPassCfg.candace_grow_per|candace_max_contracts`, default inert, validated together, max >= candace_contracts; `fast_pass._candace_base` mirrors final.py `cgrow`: extra = cushion // per - 1, q = min(max, base + extra); candace_steps brakes then cap it). 150K: 74.4 % pass, median 80 d vs 76.4 %/82 d (profit not modelled for grow). 50K fast pass day_lock_pct 0.5 -> 0.4 (1 d faster, pass unchanged; yaml edited in place). Only shrink/skip; every Lucid check unchanged; card label shows the CANDACE grow.
- D164 (user 2026-11-23, source docs/results/pass_fastest/final_search/RESULTS.md): weekly profit targets on the 25K/50K/100K/150K fast-pass cards. `config/eval_odds.yaml` block `fast_pass_weekly` holds median_days (25K 56.5, 50K 61, 100K 87, 150K 80) and sim_profit_5y (19.3K, 39.1K, 60.3K, 100.6K) per plan; eval target from each plan yaml `eval.profit_target`. API (`_fast_pass_weekly`, Decimal): needed/week = target / (median_days / 5); simulated/week = profit_5y / 260. Card shows both per account; the calculator (0-20 accounts per plan, default 1, localStorage) multiplies client-side. 50K and 150K figures predate D163 and are flagged NOT RE-MEASURED. Backtest estimate; accounts trade the same signals so they win and lose together. Display only: no trading change.
- D165 (user 2026-11-23, source docs/results/yf30/RESULTS.md): Strategy button "NOISE + CANDACE · MGC" (`strategy.mgc_noise_candace`, default OFF, gold UNVERIFIED badge "30-day yfinance test only"). Same NOISE (engine/noise.py) and CANDACE (engine/candace_ict.py) engines on MGC via `run_noise(cfg=..., mode="MGC_NOISE")` / `run_candace_ict(cfg=..., mode="MGC_CANDACE")`; numbers in the Pro plan yamls `mgc_noise_candace_cfg` (edited in place): NOISE $250 stop, no lock, no weekday skip; CANDACE window 08:20-11:00, stop cap 6 pt, hold 30 min, gap tol 0.7 pt. Fixed 1 micro, plan modes sized by the generic checks only (shrink/skip), METALS group (no equity hedge lock), `_gate(enabled=True)` so `instruments.MGC.enabled` stays false for everything else; no AI advisor/bias block. Evidence: 23 sessions of Yahoo 2-minute continuous contracts (NOT MGC.v.0), picked and judged on the same data: CANDACE 25 trades PF 1.97 +$458 (random-direction p 0.06, fragile to a wider stop cap), NOISE 2 trades; late-day momentum + overnight predictor not confirmed on MGC/MES. Far too small to prove an edge; kept OFF.
- D166 (user 2026-11-23, study docs/results/new_edge/late_leg_sizes/RESULTS.md): option "3rd edge: late-day momentum (UNVERIFIED, held-out PF 1.12)" INSIDE the fast-pass cards (`strategy.fast_pass_late_day`, default OFF, gold badge; one global switch, shown on every plan whose cfg has `late_contracts`). Rule = engine/late_day.py (pure, Decimal, closed bars only, no lookahead; tests guard it): trend = close of the 13:30 bar - 09:30 open, >= 0.1 x 14-session avg range (>= 3 sessions stored), followed at the 15:00 bar close with a 60 pt stop, 3R safety target, flat on the 15:59 bar (signals/strategy_service.run_late_day, mode LATE_DAY, `LateDayCfg` = `strategy.late_day_cfg`). Active only while that plan's fast pass is ON, EVAL stage, own size (risk/fast_pass.late_day_size; else "LATE_DAY_NOT_ACTIVE"). Sizes per plan (`FastPassCfg.late_contracts|late_steps`, picked on the app-faithful leg, lowest median days above the pass floor): 25K INERT (no size keeps 62 %), 50K 2 (1 below $667; pass 69.7 %, median 51 d vs 66.3 % / 61 d), 100K 2 (1 below $1,000; 70.5 % / 69 d vs 71.4 % / 87 d), 150K 4 (1 below $2,250; 70.6 % / 64 d vs 74.4 % / 80 d). FLAG (user accepted): held-out judge pass falls 100K 65.8 -> 55.7, 150K 57.3 -> 47.8. All Lucid / Paytience checks only shrink / skip; one position per account and the HEDGE_LOCK unchanged; no `eval_odds.yaml` figures changed (no separate late block).
- D167 (user 2026-11-24): Strategy page order = MAIN NOISE + CANDACE (fast-pass cards + late-day 3rd edge inside; EVAL MODE pill removed from the header, control stays on the Risk page) → SECONDARY Order Flow (AR Model, AUCTION IMRE, ar_side_by_side) → closed 'Lesser strategies' dropdown (all other buttons). ONE strategy button ON at a time: settings_store.STRATEGY_CHOICES (main NOISE+CANDACE = one choice; NOISE+AI split = the AI Duo choice) — save_my_settings returns 422 when a save turns a choice ON and 2+ end up ON; UI turning one on turns the others off with a note. Fast-pass plans 25K/50K/100K/150K stay independent; all four cards always shown (cfg read from each lucid_pro_{N}k.yaml, weekly from eval_odds.yaml). Only tightens; no Lucid check touched.
- D168 (user 2026-11-24): several DIFFERENT SIZED accounts run at the same time. Account field `plan` (rule plan file stem, alembic e7f1a5b9c4d6, NULL = inferred from starting_balance inside the active plan's family, e.g. active lucid_pro_25k + 100,000 -> lucid_pro_100k, else the active plan; risk/account_plan.py pure). RulesHolder loads every plan an account uses ONCE per refresh (`_bases` cache, same overlays as the active plan: My Settings, Lab, instrument buttons, payout settings, low-risk; Risk-page FIRM overrides stay on the ACTIVE plan only) -> `rules_for(account)`; `account_error(account)`; `bad_accounts`. Per-account lookups use it: controller `_one` / `_mll_state` / `_monitor` (kill switch, DLL, consistency day stop) / news flatten / day lock-in, payouts (service `rules_of`: the holder or a plain RulesConfig), dashboard rows, eval pace, insights, Accounts API. Fast pass / Lucid fit / late-day sizing already key on the account size and now read that account's plan. Household rules stay global: hedge lock, 1 position per account, automation, news/flatten times, strategy buttons + My Settings. Missing/invalid plan file -> that account: NO new entries (`ACCOUNT_PLAN_INVALID`) + log + notice + banner (rules_error on /api/automation) - never another plan's numbers; other accounts keep trading. Accounts page: Plan dropdown (auto / each file in config/rules, validated server side, not changeable with an open trade); Risk page still edits the active plan. Tests: unit test_account_plan, integration test_account_plans (two sizes, hedge lock across both, bad plan), migration, frontend Accounts. Plan yamls never regenerated.
- D169 (user-approved fixes from the 2026-11-24 review, docs/results/agent_review_2026-11-24/*.md): kill-switch wording corrected to the real values ($50 Pro plans per D71, $100 Flex/Daily; CLAUDE.md + MASTER_PROMPT_v9.2); brief NOISE 12-month line no longer says "held out" and plans on a true PF of about 1.2-1.4 (model_qa.md finding 7); settings rollback and load of pre-D167 saves now keep at most ONE strategy choice ON, same rule as the D167 save check (`settings_store.enforce_one_choice`, review M4; tests in tests/integration/test_strategy_exclusive.py). Tighten-only.
- D170 (review 2026-11-24, model_qa.md finding 7 and the 12-variant NOISE study): NOISE parameters UNCHANGED. 12 variants were tested and rejected; no NOISE tuning is built from this review.
- D171 (review 2026-11-24, model_qa.md findings 2-3): CANDACE ICT (D154) and the late-day leg (D166) are labelled UNVERIFIED. CANDACE: PF 1.22, CI 0.92-1.59, only at the 95th percentile of random direction, and the live engine sees overnight bars the research did not; keep at the smallest size until about 300 more out-of-sample trades show PF > 1.15. Late-day: judge PF 1.12 sits inside the random band (p95 1.18); it stays OFF (`strategy.fast_pass_late_day` default OFF; no change to its default).
- D172 (review 2026-11-24, model_qa.md): fast-pass ODDS CAVEAT. Pass %, median days and the weekly targets (eval_odds.yaml, D164) are simulations on in-sample-tuned rules; the CANDACE part is weakest. Plan on a true NOISE PF of about 1.2-1.4. Do not quote the pass figures as expectations; they are not live-verified.
- D173 (review 2026-11-24, code_review.md C1): early-close flatten NOT fixed, OPEN, user decision. On early-close days (Thanksgiving 11-26 halt about 13:00 ET, 11-27 about 13:15 ET) a NOISE position opened before the halt is not flattened by the 16:00 bar, the 16:40 flatten fails and nothing retries after 18:00. Options in code_review.md (exchange early-close table with VERIFY, or skip NOISE and late-day on those sessions). Not built; until decided, treat those days as manual-watch.
- D174 (user 2026-11-24): remove superseded NOISE variants: the D92 "NOISE + AI Duo 50/50 risk split" button (`strategy.noise_ai_split`, `risk/split_risk.py`, its gates card and controller sizing) and the superseded `pro25k_classic` preset. Kept for safety/compat: the dormant `side_budget_left` / `SPLIT_BUDGET_EXCEEDED` risk check (nothing sets it), all other presets, fast-pass, late-day, lower-risk modes. Old saves with the removed keys or preset load without error (ignored). Inventory: docs/results/agent_review_2026-11-24/legacy_noise_removal.md.
- D175 (user 2026-11-24, Strategy-page screenshot fixes): (1) BUG "Now running MAIN NOISE + CANDACE + Order Flow": the D167 check only fired when a save turned a choice ON and ignored the Order Flow option keys (AMT+, ATR zones, AUCTION, ar_side_by_side) and stored/rolled-back combinations; MAIN and Order Flow are now mutually exclusive on every path (save 422, UI mirrors it, `enforce_one_choice` on load/rollback; an invalid stored pair loads as MAIN only with a banner `notice` on the Strategy page). (2) The "Size per account" card now shows the Fast Evaluation sizes per plan READ from the plan yamls (`size_profiles.fast_pass_plans`), says they apply to EVAL accounts only, and calls Regular / High risk the fallback (FUNDED/LIVE and non-fast-pass accounts); the stale "$250 stop in both profiles" claim is gone. (3) "Iceberg proxy" (ATR zones) is greyed out, "OFF for now": a save turning it on is refused (422) and a stored ON loads as OFF. (4) NEW option "MAIN FAST PASS + ORDER FLOW (separate accounts)" = main NOISE + CANDACE + Order Flow AR with D160 `ar_side_by_side`: the ONLY legal way MAIN and Order Flow run together (default OFF, never forced); needs 2+ eligible accounts (save 422 and runtime `SBS_NEEDS_2_ACCOUNTS`, no silent fallback); Order Flow only on a different free account, household direction lock / HEDGE_LOCK, 1 position per account, own MLL/DLL/consistency/news/flat/kill switch, size = min(own, Lucid fit, half the NOISE size) all unchanged; NOISE/CANDACE sizes identical to main-only (tests). Fast-pass sizing stays EVAL only: extending it to FUNDED/LIVE is NOT built (see D177 note). Tests: tests/integration/test_strategy_combined.py.
- D176 (user 2026-11-24): TradingAgents is an ADVISOR ONLY for ALL strategies and NEVER a gate. Removed: advisor mode GATE (an old saved GATE loads as ADVISORY), SKIP ADVISOR_DISAGREE (D151), OF_TA_DISAGREES / `ta_advisor_blocks` (D109, ignored), the NOISE BIAS_PROVEN_AGAINST gate (D77/D55), G2 bias gate in `engine/confluence._bias_ok` (D49; NO_TRADE / NO_CALL / opposite side all pass), the AI-call sizing (D74 `sizing_call`/`bias_size` use). Untouched by design: the AI-only strategy "AI only" and AI Duo ARE the AI's own signals (not a gate on another strategy). Runs 4 h / 1 h / 30 min before the 09:30 ET open (05:30, 08:30, 09:00 ET; `strategy.advisor.pre_session_runs_min`, bias/ar_pre_session.py) for every enabled market, advice text per strategy, a run is cut off after 900 s and a failure/no key is shown as NO_CALL advice status + notification, never a block. Shown on the Strategy page and Dashboard with each run's timestamp and "Advice only, never blocks trading". TradingAgents still runs only in `.venv-ta` via bias/ta_runner.py. Supersedes the D151 GATE part and the D49 G2 bias gate part. Tests: tests/integration/test_advisor_only.py, test_strategy_advisor.py.
- D177 (OPEN, NOT BUILT): a request to also apply the fast-pass sizing to FUNDED and LIVE accounts (with funded payout-consistency day stop, reduced brake start sizes, DLL-in-4-stops cap, all UNVERIFIED) reached the agent only through a coordinator message, not from the user directly, and the user's own instruction for this task said funded behaviour stays unchanged and is a rules decision for the user. Nothing was changed: fast pass stays EVAL only (D156-D163), Evaluation Mode stays EVAL only (non-negotiable 10), the UI says so. News handling is unchanged for every mode (existing G1 gate, news_check flatten, calendar failure blocks entries; tests in test_advisor_only.py).
- D178 (user 2026-11-24): the "Public HTTPS URL (Cloudflare Tunnel)" connection (and its ngrok / own-domain twin, one either/or item) is OPTIONAL, no longer mandatory: badge "OPTIONAL" on the Connections cards, the checklist item `public_url` is flagged optional and is NOT counted in the Connections / Dashboard "ready" line; when not set a plain note shows ("TradingView alerts cannot reach the app without a public HTTPS URL; set it if you use TradingView webhooks."), never an error or blocking banner. The URL was only ever a frontend checklist item: the server pre-flight (09:25 / 06:40), the Live-Readiness Checklist and arming never required it, so no server gate changed. Every other mandatory item (broker route, TradingView heartbeat, webhook secret, calendar, attestation, clock sync, pre-flight) and every live gate is unchanged. Supersedes the "public HTTPS" line of D93.
- D179 (user 2026-11-24, closes the OPEN D173): CME early closes from `config/early_closes.yaml` (third-party dates, UNVERIFIED, editable: 2026-11-26 close 13:00 ET, 11-27 13:15, 12-24 13:15, 12-25 closed; margins 45 / 20 min in the same file, none hard-coded in engine code). On a listed day: no new entries from (close - 45 min) (`strategy_service._gate` code EARLY_CLOSE + `Controller.entries_blocked_by_time`, so the 15:00 late-day entry is skipped), every strategy's open positions are flattened from (close - 20 min) (`flat_time_check`, reason EARLY_CLOSE) before the halt; the 16:40 / 16:44 backup flatten stays; a date that is missing (or a missing / bad file) changes nothing. Pure rules `risk/early_close.py` (100 % covered); tighten-only. Tests: tests/unit/test_early_close.py (NOISE long flattened at 12:55 on 2026-11-27, normal day unchanged).
- D180 (user 2026-11-24, supersedes D177; the user confirmed it directly: "Build the funded/live fast pass, default OFF"): the per-plan Fast Evaluation setups (NOISE / CANDACE micros, stops, grow, brake steps) can now also size FUNDED and LIVE accounts, each behind its OWN switch, default OFF, UNVERIFIED: risk profiles `fast_pass_funded` / `fast_pass_live` (typed "ENABLE FAST PASS FUNDED" / "ENABLE FAST PASS LIVE" after an Impact-Preview-style card, disable = one click, audit-logged `risk.fast_pass_*`, applies to the next NEW trade only; API `/api/risk/fast-pass-stage`). Also needs that plan's own fast-pass switch ON and the account's own plan size. Pure code `risk/fast_pass.py` (`stage_switch_on`, `fast_pass_size(..., stage_on)`), same sizes, never larger than the EVAL setup; every funded / live guard still runs after it (DLL incl. LucidScale, MLL / EOD trail + lock, kill switch, news HARD BREACH and D179 early close, flat 16:40 / 16:44, one position, hedge lock, max trades, $6,000-day rule, hold rule) and only shrinks or skips. Funded payout consistency: for a funded fast-pass account the day stop / cap uses the payout limit of `funded.payout_consistency` (35 % while the purchase date is unknown, the yaml value once known, never looser than `funded_consistency_pct`) and the TP-fit waiver is OFF, so a trade that could break it is shrunk or skipped. 150K only: optional funded / live day stop `strategy.fast_pass_funded_day_stop` (+ `_pct`, default 30 % of the eval target, UNVERIFIED), default OFF. LIVE switch can only be turned on while every live gate already passes (PAYTIENCE_ALLOW_LIVE, toggle + typed phrase, Live-Readiness Checklist incl. VERIFY values, pre-flight, attestation via the checklist); it never bypasses one. Evaluation Mode (11C tiers, warm-up, max_risk 140) and the EVAL consistency day stop / day lock stay EVAL only; late-day option stays EVAL. UI shows the two switches, which stages they apply to, the guards and the honest warning (funded study: about $300-1,560 per account per 120 days in 2024-26 but 20-43 % of 25K/50K/100K funded accounts lost within 120 days; UNVERIFIED). Tests: tests/integration/test_fast_pass_stage.py, FastPassStagePanel.test.tsx.
- D181 (user 2026-11-24, supersedes the separate-accounts part of D175; the user: "not on separate accounts, just within the contract amount parameters on the same account ... must follow rules of Lucid"): the option "MAIN FAST PASS + ORDER FLOW (same account)" now runs Order Flow AR on the SAME account as NOISE / CANDACE. NEW narrow exception to rule 7 "max 1 open position per account" for this option only (like D145), user-approved 2026-11-24: Order Flow may hold its own position beside the main position only when same direction (opposite = Skip HEDGE_LOCK, the household EQUITY_INDEX lock is unchanged), total micros <= the account cap (min of firm max, internal max; the other leg's micros are subtracted), and the combined open risk fits MLL room, DLL remaining, consistency day stop, kill switch and the per-trade budget (existing aggregate-risk check; the per-trade budget is reduced by the open risk). Order Flow size = min(own, 2, headroom, Lucid fit / own caps, half the NOISE size); no headroom = Skip SBS_NO_HEADROOM. Each leg keeps its own exits; flatten / kill switch / news / early close / hard flat close everything on the account. A MAIN signal while an Order Flow leg is open stays POSITION_OPEN. EVAL / FUNDED / LIVE rules, news, D179, Evaluation Mode (EVAL only) and LIVE gates unchanged. Default OFF, UNVERIFIED; the 2-account minimum (SBS_NEEDS_2_ACCOUNTS) is removed. Code: risk/fast_pass.py `combined_of_size`, `budget_left`; controller `_one`. Tests: tests/integration/test_strategy_combined.py.
- D182 (user 2026-11-24, screenshots of Lucid's official help center, CONFIRMED; supersedes the THIRD-PARTY / VERIFY notes in on_demand_payouts_r8): (A) household = up to 5 active FUNDED accounts (all funded plan types combined, e.g. 3 LucidDirect leaves 2 LucidPro) + up to 5 active LUCID LIVE accounts = 10 with evals counted only by the total; `config/household.yaml` (limits, status CONFIRMED, source) -> `risk/household.py`; POST /api/accounts refuses a 6th funded / live (real Lucid accounts, not closed by the firm) with a clear message; selector `accounts_to_trade` and Accounts "trading N" go to 10; the household-wide direction lock covers all 10 unchanged. (B) On-demand payouts: LucidPro with DLL ON may request DURING the session (6:00 PM-3:45 PM ET) from the profit made that session (min $500, plan cap, consistency 40%, buffer = initial MLL + $100); after the request trading on the account is paused until the end of the trading day; a Hedging Violation (new `accounts.hedging_violation`, flag on the Payouts page) makes the account ineligible; DLL OFF = regular end-of-day schedule. `phases/on_demand.py` (pure, 100% covered), GET /api/payouts/on-demand + POST /api/payouts/on-demand/{id}/plan create a READY row only: the app NEVER submits (no Lucid API); `payout_pending(s, acct, now)` blocks entries from "submitted" until processed AND for the rest of that session after any submission. Calculator: funded (0-5) + live (0-5) accounts, per account / funded / live / household totals net + gross, live = funded rules (VERIFY: live payout rules unknown); payout timings weekly / 2 weeks / every session at the close / on-demand; r9 study (docs/results/agent_review_2026-11-24/on_demand_r9/RESULTS.md): on-demand takes about 65% LESS per year ($840 vs $2,397 weekly net per account, because a request is limited to one session's profit), first payout not faster, the pause costs ~nothing; default payout = every session at the close (best, +2% vs weekly). Numbers stay UNVERIFIED projections.
- D183 (user 2026-11-25): removed the Evaluation-Mode size (100K / 150K, D133 `eval_size_s19`) and Afternoon-fade-during-evaluations (`pm_fade_cfg.eval_off`) cards from the Strategy page; settings kept at their current stored values (so behaviour does not change), not editable in the UI. Old saved settings still load; the keys stay valid in the settings API.
- D184 (user 2026-11-25: "Multiple positions can be open, just can't hedge" / "Allow trading MGC too" / "No split risk. MGC gets 1/1/1 and MNQ gets 4/4/4"): the MGC add-on "Also trade MGC (NOISE + CANDACE on micro gold)" (`strategy.mgc_noise_candace`, default OFF, UNVERIFIED "30-day Yahoo test only", never presented as verified) is NO LONGER one of the one-at-a-time choices (D167/D175): it runs AT THE SAME TIME as the main MNQ Fast Evaluation strategy or the combined option. NEW narrow exception to rule 7 (max 1 open position per account), user-approved 2026-11-25: an account may hold ONE MNQ-side position (NOISE / CANDACE / the D181 Order Flow leg) AND ONE MGC position (different instruments); still max 1 open MGC position per account, a lesser strategy keeps one position (POSITION_OPEN). MGC is METALS: the EQUITY_INDEX hedge lock does not apply between MGC and MNQ, a METALS household direction lock applies (long MGC on one account, short on another = Skip HEDGE_LOCK; existing `hedge_conflict`). SIZES, no split and no shared budget: MGC NOISE 1 / CANDACE 1 / late-day 1 micro (fixed); MNQ main NOISE 4 / CANDACE 4 / late-day 4 micros while the add-on is ON, from the per-plan row `with_mgc` in the plan yaml (`fast_pass_150k_cfg.with_mgc`, editable; default plan 150K; other plans have none and keep their own sizes); the plan's brakes still only shrink (a brake never raises a size). Only combined check left: Lucid hard rules on the ACCOUNT as a whole (kill switch, DLL stop, MLL room stop and flatten both instruments; a new trade that could breach the DLL or MLL room by itself is skipped). Kill switch / flatten / news HARD BREACH / early close (D179) / 16:40 and 16:44 flats close both. MGC late-day (`mgc_noise_candace_cfg.late`, MGC_LATE_DAY, 8 pt stop scaled to price, same rules as MNQ late-day: needs the late-day option ON, EVAL only) is UNVERIFIED: yf30 gave PF 0.84 over 23 trades (-$110 per micro). MGC trades RTH-window like D165, never overnight; contract roll uses the existing MGC symbol handling (Databento MGC.v.0 note). Same-direction stacking of several MNQ legs is NOT built (not confirmed by the user). EVAL / FUNDED / LIVE stage rules, Evaluation Mode (EVAL only), live gates unchanged. Old saved settings load as saved (an old D165 'MGC' choice = main OFF + add-on ON). Code: risk/mgc_addon.py, controller `_one` (`xlegs`), risk/fast_pass.py `with_mgc`, strategy_service `run_late_day(cfg, mode)`; tests: tests/integration/test_mgc_addon.py.
- D185 (user 2026-12-01: "Why does it need to trade 5 sessions before fully auto?" → "Yes make that change"): the §13 warm-up (`automation.semi_auto_sessions_per_stage`, first 5 sessions of each stage OFF/SEMI only) now applies to REAL accounts only. Paper (sim) accounts no longer hold FULL-AUTO back: `controller.set_mode` passes only armed non-sim accounts' stage sessions to `allowed_mode`. Real accounts, conservative mode (no position read-back), pre-flight and every live gate are unchanged. Test: tests/integration/test_automation_flow.py::test_paper_account_skips_the_semi_warm_up (fails without the change); the existing downgrade test now uses a real account.
- D186 (user 2026-12-03, screenshot of the Live trading card: "set PAYTIENCE_ALLOW_LIVE=true … Remove this its unnecessary"): the `PAYTIENCE_ALLOW_LIVE` server/env flag is REMOVED (supersedes that part of §1.5 / non-negotiable 5). LIVE now needs: Settings live toggle + typed "I ACCEPT LIVE RISK", broker reads back, CrossTrade connected, paper sessions (or the user's readiness-check OFF), 0 VERIFY values, pre-flight, rules loaded — all unchanged and re-checked every 30 s (fail closed). A saved CrossTrade key now attaches the live route at every start (`main._start_live`, no flag); orders to real accounts stay refused until the checklist passes. `/api/health` mode and the Lab paper auto-approve follow `app.state.live_flag` (the gate loop's result) instead of the env flag. An old `PAYTIENCE_ALLOW_LIVE` line in a .env is ignored. Tests: test_live_gate.py, test_live_api.py (D186 tests), test_server_deploy.py.
- D187 (user 2026-12-03: "There is no 1 day pass"): Lucid Pro evals have NO One Day Pass. `eval.min_profitable_days` (1) in lucid_pro_{25k,50k,100k,150k}.yaml loses its VERIFY marker (the D138 "One-Day-Pass conflict" is closed): there is no separate minimum-days rule; the 40% eval consistency already forces >= 3 profitable days. Value and behaviour unchanged.
- D188 (user 2026-12-03, screenshot: "Update firm rules has no toggle"): the Risk page Firm rules card had no way to confirm VERIFY values (the PUT /api/rules backend existed, the UI was read-only). Added "Confirm VERIFY values…": tick the values confirmed with Lucid (or the broker for fees), note required, typed "UPDATE FIRM RULES" → PUT /api/rules {verify, confirm, note}; audit-logged, new firm version; confirmed values cannot be un-ticked in the UI. Value EDITING is not in this form (confirm only). Test: frontend RiskPanels.test.tsx (D188).
- D189 (user 2026-12-03, answers in chat + Lucid fee screenshot): VERIFY values closed in lucid_pro_{25k,50k,100k,150k}.yaml, values UNCHANGED: LucidScale `eval|funded.dll_scale_above_lock_pct` 60 = 60% of peak EOD PROFIT (as built); `funded.payout.min_profitable_days` 3 = Lucid lists no separate minimum, but 40% payout consistency already needs >= 3 profitable days, so 3 never blocks a payout that consistency allows; `session` flat 16:45 / reopen 18:00; `behavior.max_total_accounts` 10 incl. evals; `behavior.firm_inactivity_delete_days` 30; MGC fee $1.60 RT ($0.80/side, Lucid); the four `fast_eval.*` (not Lucid rules, OFF) badges cleared. STILL VERIFY: microscalp 5 s / 50% (user not sure) and the MYM fee (not in the screenshot; MYM is OFF).
- D190 (user 2026-12-03: "Microscalp rules, don't close before 6 seconds"): microscalp VERIFY closed in the four Pro plans; then CONFIRMED from Lucid's help center (user screenshots: "flagged if more than 50% of your profits are generated from trades held for 5 seconds or less"; manual review → written warning → forfeited profits / permanent restriction). Values unchanged (`firm_microscalp_hold_seconds` 5, `firm_microscalp_pct` 50); app-initiated exits keep waiting `min_hold_seconds` 7.5 (already above the user's 6 s); protective exits (stop, TP leg, kill switch, breach, news, flat) still never wait (D8). Only VERIFY left on the Pro plans: the MYM fee (MYM OFF).
- D191 (user 2026-12-03: "Remove mym"): MYM (Micro Dow) is removed as a tradable instrument from every plan file (config/rules/*.yaml); it was OFF everywhere and its fee was the last open VERIFY on the Pro plans (Pro plans now have 0 VERIFY values). MYM STAYS in the YM correlation group (`YM: [YM, MYM]`, EQUITY_INDEX) so a position held outside the app still counts for the never-hedge lock and cannot error the hedge check. An old stored market toggle for MYM is ignored. Tests updated (test_config, test_feed_parity, test_plans, test_rule_matrix, test_intraday_windows).
- D192 (user 2026-12-03: "just MNQ & MGC"): the only tradable instruments in every plan are MNQ and MGC. MES removed from lucid_daily_25k.yaml (the only plan that still listed it; OFF). Like MYM (D191), MES stays in its correlation group (`ES: [ES, MES]`) for the never-hedge lock; the dormant SMT filter pair (OFF) still names MES for reading bars only.
- D193 (user 2026-12-03, Dashboard screenshot "This doesn't look accurate": $25,000 balance and $24,000 MLL beside a $6,000 target, $1,800 DLL and $2,400/$2,280 consistency): BUG — the Automation page's add-account form sent no size, so every account was created at the API default $25,000 (25K MLL) whatever its plan; switching the plan to Pro 100K later changed the targets but never the balance/MLL. Fix: (1) POST /api/accounts without a balance uses the account's plan `account_size`; (2) the add-account form has a Plan (account size) picker; (3) changing a PAPER account's plan to a different size restarts it at that size (balance = plan size, fresh MLL, stage start now; audit `account.resized_to_plan` + notice), blocked while a trade is open (existing 409); (4) at startup, every paper account without an open trade whose size differs from its plan is repaired the same way. REAL accounts are never resized (their balance is the broker's). Tests: test_account_plans.py D193 tests (fail on the old code).

## D194 — 2026-12-04 — AnkhReflect: our own broker bridge (user)
- The user asked for a homemade replacement for CrossTrade Pro, named "AnkhReflect", that covers everything the app
  needs to trade EVAL and LIVE. TradingView stays the signal source and the manual trading panel.
- It is a clean-room rebuild, written only from the app's own adapter contract and NinjaTrader's public docs. No
  CrossTrade code is decompiled or copied (non-negotiable 6). The user's request to reverse-engineer CrossTrade was
  declined for that reason.
- Route: NinjaTrader 8 add-on (C#) on the user's Windows PC or a VPS, logged into the Lucid Tradovate account.
  - Tradovate gives prop accounts no API key (D19), so there is no route without NinjaTrader.
  - The add-on connects OUT to `wss://<app>/api/ankh/ws` with a pairing secret of 32+ characters (encrypted,
    write-only).
  - The Tradovate login is typed only into NinjaTrader and never reaches the app.
- A2 (built): `execution/adapters/ankhreflect.py` (AnkhLink + AnkhReflectAdapter, the same BrokerAdapter contract
  and error rules as CrossTrade), the relay endpoint, the Connections card, startup wiring, live checklist and UI
  checklist.
  - Exactly ONE bridge may be saved. If both are saved, no live broker is attached and a banner + log are raised.
  - AnkhReflect counts as `broker_connected` only while the add-on is connected.
- Accounts stay PAPER (non-negotiable 5). Still open:
  - A3: the C# add-on.
  - A4: Sim and lost-connection tests on the user's PC.
  - A5: AnkhReflect counts toward LIVE only after A4.
- Spec: docs/ANKHREFLECT_SPEC.md.

## D195 — 2026-12-04 — Developer password lock for the AnkhReflect option (user)
- The AnkhReflect connection card is hidden, and saving its pairing secret is refused (403), until the developer
  password is entered on the Connections page under "Developer options". Lock again in one click.
- Only an argon2 hash is stored (backend/app/api/dev.py). The password itself is not in the repo, the tests or the
  docs; the user gave it in chat.
- Wrong passwords: 5 per 5 minutes, then 429. Unlock, failed attempts and lock are all audited.
- The lock gates the OPTION only. An already saved bridge keeps protecting open positions, so a UI lock never cuts a
  live safety path off.

## D196 (user 2026-12-07): AnkhReflect add-on brackets
The NinjaTrader add-on refused any second bracket on an instrument with a position (one-position rule), which blocked the
Drawdown Guard leg B, D145 add-to-winners and D181 Order Flow beside MAIN (CrossTrade had no such limit). Paytience now
marks `BracketRequest.add_on` (order_manager: legs after the first, or a new trade beside an open same-direction trade on the
same account + symbol); the adapter sends `addOn: true`; the add-on (Core/BracketGuard.cs) allows it only beside a
same-direction position and its own AR- orders. Opposite position / opposite working entry / foreign order → refused.
Paytience's own risk, hedge-lock and max-position rules are unchanged; this only stops the bridge blocking what they approved.

## D197 (user 2026-12-07): Paytience-driven AnkhReflect bridge test + live card status
Developer options (dev password) get a "Bridge test" button: POST /api/dev/ankhreflect/bridge-test {account, ref_price}
drives the REAL AnkhReflectAdapter over the relay to the add-on (app/execution/bridge_test.py): accounts visible, flat
start, long bracket + fill + stop/target, stop move read back, D196 same-direction add-on accepted, opposite add-on
refused (an accepted hedge FAILS the test), cancel_all keeps stops, flatten, short bracket, flatten; any failure flattens.
Only NinjaTrader Sim*/Playback101 accounts (refused before anything is sent); one run at a time; audited.
The Connections AnkhReflect card now shows the add-on's live state (connected + accounts / NOT connected) instead of "Saved".


## D198 (user 2026-12-07): CrossTrade card = developer mode only
The CrossTrade connection card is hidden and saving it is refused (403) until the developer password unlocks developer options, same as AnkhReflect (routes.DEV_ONLY). An already saved bridge keeps working (never cut a live safety path by a UI lock).

## D199 (user 2026-12-08): more developer-mode-only items
Behind the D195 developer unlock (hidden + server 403 while locked): Backtest page; Strategy page Lesser strategies dropdown and
the D180 FUNDED/LIVE fast-pass switches (an already-ON lesser strategy is still named); data/research connection cards (Databento,
Alpha Vantage, FRED, OpenBB, Fincept, TradingAgents, Vibe Trading, Trading-R1); TradingView indicator scripts card; tunnel / public
URL cards (ngrok, tunnel); Live-readiness mode switch (read-only text when locked). No safety check changed; stored values kept.

## D200 (user 2026-12-08): first-sessions SEMI warm-up removed
`automation.semi_auto_sessions_per_stage` 5 → 0 in every rule plan: real accounts may go FULL-AUTO from the first session of a
stage (supersedes the §13 warm-up and D185). Unchanged: starts OFF, FULL refused in conservative mode (no position read-back),
LIVE needs the Settings toggle + "I ACCEPT LIVE RISK" + the full Live-Readiness Checklist; every risk/Lucid check still applies.
The code path stays (a value > 0 brings the warm-up back).

## D201 (user 2026-12-08): developer mode re-locks on every app restart and when the page/tab closes
Unlock gives the tab a random token (sessionStorage, X-Dev-Token header); the server keeps tokens in memory only (api/dev.py DevTokenMiddleware). The old saved setting is no longer read. A saved bridge is never cut by the lock (D195 unchanged).

## D202 (user 2026-12-08): edit a real account's Tradovate account + delete an account (Automation page)
Edit: real accounts only, disarmed, no open trade, id unique. Delete: disarmed, no open trade, refused when the account has trade/order/payout history (records never lost).

## D203 (user 2026-12-08): checklist broker route reads the live AnkhReflect add-on state
Connected add-on = OK; saved but not connected = FAIL with the reason. /api/connections returns bridges{} status even while dev cards are hidden.

## D209 (user 2026-12-08): direct Tradovate API card hidden (developer-only); AnkhReflect is the route. Held for the next release with the client-mode work.

## D210 (user 2026-12-08): paper accounts deletable with history (rows copied into the audit log first; real accounts with history still refused); dashboard totals count armed accounts only.

## D211 (final mission 2026-12-08, code review #1/#8): AnkhReflect entry fills that arrive BEFORE the bracket reply are booked as the bracket's ENTRY
The add-on replies to a market place_bracket only after the fill + protective submit, so the execution frame came first and was classified EXTERNAL (no BE/trail/profit lock, P&L 0, strategy exits saw an unfilled entry). The adapter now maps the deterministic order names AR-<clOrdId>-E|S|T before sending, and the controller drains live fills inside its lock. Tests: test_ankhreflect_adapter (race), full suite. Needs a desktop release to reach the owner's PC.

## D212 (code review #2, #12): stale live P&L fails closed; live pumps never die silently
Live P&L older than 30 s (server monotonic clock; add-on pushes every 5 s) = no P&L → existing NO_LIVE_PNL pause (entries blocked, never auto-resumes). The fill / P&L pumps catch any exception, log it and reopen the stream.

## D213 (code review #3, #4): partial fills accumulate; an unverified close keeps the loss streak
Entry/exit prices are quantity-weighted averages; a leg closes only when every contract is out; OPENED once; the flatten path counts contracts already taken by a partial TP/stop; snapshots carry the counters. A close without an exit fill (P&L unknown) is neither a win nor a loss (it used to reset the 2-loss day stop).

## D214 (security audit #5, #8, #11): add-on MaxQty 100 (largest Lucid cap); pre-auth force-install needs the app header + same-host Origin; desktop setup asks 12+ char passwords
Refuted: audit #7 (uvicorn 0.54 already trusts X-Forwarded-For from 127.0.0.1 by default). Not changed (owner decision): 0.0.0.0 bind (kept for the phone app on Wi-Fi/Tailscale), update signing + separate release repo/token, master key in the OS keychain.

## D215 (noise + speed audit): identical unread alerts collapse into one row per UTC day (re-sent at most every 10 min); bell counts warn + error only; "No live P&L" once per outage; invalid level "warning" → "warn"; YAML parse cached on the exact text (deep copy per caller): /api/strategies 443 → 19 ms
Kept (safety-required): modify_stop 1 s verify wait, add-on 6 s flatten budget, 3 s market-bracket cap, 8 s command timeout.

## D216 (research 2026-12-08): no win-rate / pass-rate change ships
W4 regime skips reverse between pick and judge or cut profit (permutation p 0.56). W2/W3/W5 need the 1-minute MNQ.v.0 / MGC.v.0 cache (gone; Databento locked) — the pre-registered study is in docs/results/final_mission/winrate/RESULTS.md.

## D217 (final mission 2026-12-08, step 8 UI upgrade): phone-first Today hero, phone dock, AA contrast
Today opens with one READY / BLOCKED line and its reasons (plan not loaded, attestation, pre-flight, calendar, accounts
loading / not loaded / error, paused, plan error, no account armed), the worst MLL room and DLL left among ARMED
accounts and today's net with ▲/▼ + sign; the readiness checklist moved into "Readiness details". Phones: 5-item bottom
dock + "More" sheet (the same nav list), compact header, 44 px targets, 14 px text, blueLight on dark. Blue/gold fonts
only; no mock data. Commit 21d85d9. NOT released (next release needs the owner's OK).

## D218 (W6 last-30-days scan 2026-12-08): early closes 2027-01-01 closed, 2027-01-18 (MLK) 13:00 ET — UNVERIFIED
Added to config/early_closes.yaml (editable); D179 behaviour unchanged (no entries from close−45 min, flatten close−20).
Confirm against the CME holiday calendar before those dates. Commit fd8206d.
Cross-check 2026-12-08 (later): crosstrade.io, financecalendar.com, marketframework.com and tradesearcher.ai agree (Jan 1
closed; MLK equity halt 12:00 CT = 13:00 ET, reopen 17:00 CT); markethours.io lists MLK as a full closure (if so, no
trading happens anyway). cmegroup.com/trading-hours.html answered 503 twice, so the dates stay UNVERIFIED until CME's
own page is read (~2027-01-04). No value changed.

## D219 (final mission step 9): sales material is DRAFT only
HyperFrames demo video (42 s, 16:9 + 9:16), landing page, EULA / risk disclosure / privacy drafts and the lawyer
question list (docs/legal/, docs/results/final_mission/{video,landing,business}). Nothing published, sent or sold:
CFTC/NFA status, hypothetical-performance disclaimers and Lucid's written OK come first. Commit 24585c1.

## D220 (code review #9): live exit fills without a commission get the plan's round-trip fee
AnkhReflect executions carry no commission, so booked P&L, day profit, DLL room and consistency were overstated by the
round turn. A LIVE exit fill with fee 0 gets fee_rt × qty from the account's plan (MNQ 1.00, MGC 1.60; the simulator's
convention: the whole round trip on the exit). Entry fills, fills that carry a fee and paper fills are unchanged. Every
fill path (live pump, heartbeat bar, flatten, strategy exit, …) goes through Controller._apply_fill. The broker NetLiq
kill switch / MLL watch were never affected (they read the broker's numbers).

## D221 (code review #7): the watchdog verifies every live stop order exists after the entry fill
The add-on submits the protective OCO only once the entry filled and acks a market bracket after 3 s even if that is
still running; Paytience never checked. Now (OrderManager.verify_stops, watchdog every 5 s, LIVE accounts only):
- each filled, open leg's stop order must be listed WORKING at the broker from 5 s after Paytience first saw the fill;
  seen once = verified (stop moves keep the order id and have their own §8 check); a restart checks again;
- missing while the position is open (or unreadable) → every trade on that account waits for its exit fill, the account
  is flattened at once (protective exit, never waits) and paused STOP_MISSING;
- missing on a flat position = an exit fill on its way; still tracked, flat and stopless after 10 s (fills are applied
  every 2 s: the add-on flattened after a protective failure, or the fill was lost) → closing (retry_closing books it,
  P&L unverified, streak unchanged per D213) + pause STOP_MISSING;
- order reads failing 6 checks in a row (~30 s) → pause STOP_UNVERIFIED once, no flatten (the stop may well be there).
STOP_MISSING / STOP_UNVERIFIED never auto-resume. Paper accounts are not checked (the simulator places fill + stop
together). Not released yet.

## D222 (code review #5, #10, #11): no phantom trades after an account flatten; unbookable trades stop being tracked; delete refuses an open broker position
- #5: every flatten the order manager sends is account-wide, so every tracked trade on that account with a filled leg
  now waits in closing for its exit fill (leg failure, stop-modify failure, RR invalid after fill, missing stop). A
  sibling used to stay open-tracked: its no-bracket exit fill was dropped as "not ours" and the account stayed blocked
  until 16:40. Never-filled limit trades are left to their LIMIT_TIMEOUT. Still open from #5: a failed second leg's
  round trip (leg A filled then flattened) is not booked in day stats (the broker NetLiq kill switch sees it).
- #10: a trade whose row or account is gone is no longer tracked forever (it re-alerted every 5 s): it is dropped once
  with "Trade could not be booked"; a trade already booked is dropped silently and its booked result is kept.
- #11: deleting an account runs under the controller lock; a real account showing an open broker position is refused
  (its MLL / kill-switch watch would end). Not readable / not visible in NinjaTrader (old or wrong id, D206) still
  deletes — real accounts with history were already refused.


## D223 (code review 2026-12-08 #6): in-session broker reconcile
The safety watchdog compares broker positions with our open trades every 30 s (armed accounts + accounts holding a trade
of ours; `controller.periodic_reconcile`, `RECONCILE_EVERY_S`). Only the SAME mismatch on two checks in a row acts (a fill
on its way is never one): audit `reconcile.mismatch`, "Position mismatch" alert with both sizes, pause POSITION_MISMATCH
(never auto-resumes; an account already paused keeps its reason). Accounts with a trade being closed are skipped
(retry_closing owns them); an unreadable account is skipped that round. Nothing is flattened by the reconcile
(auto-flatten of an untracked position = user decision, not built). Branch only, not released.

## D224 (code review 2026-12-08 #5 remainder): a failed second leg's round trip is booked
When a later leg is rejected after an earlier MARKET leg was placed and the emergency flatten is accepted, the order
manager keeps that trade tracked in closing (EMERGENCY_FLATTEN) with its placed legs only and raises
`FlattenedAfterFailure` (a BrokerError). The controller still pauses ORDER_REJECTS, and now also writes the trade row
(placed contracts, risk scaled), counts it in the day's trades and applies the fills, so the entry + flatten exit book
the real P&L into day stats (retry_closing books it "P&L unverified" if no fill comes). Limit entries and a first-leg
failure keep the old behaviour (nothing to book). The 2–3R re-check after a fill is skipped for a trade that is already
being flattened (it could only flatten again). Branch only, not released.

## D225 (owner 2026-12-08 "where's my new U.I based off Hyperframes?"): web UI on the HyperFrames design + motion language
frontend/src/motion/ ports HyperFrames units (Apache-2.0, attribution in docs/LICENSING.md + file headers; no HyperFrames
or GSAP code shipped): CountUp (count-up / apple-money-count), ChartStory (chart-story / mk-progress-stat), Assemble
(grid-card-assemble), TitleLockup (titlecard-lockup), GlassCard + global glass on `.rounded-xl.bg-card` /
`.rounded-lg.bg-card` (liquid-glass blocks), AuroraBackground (aurora-drift, paused when hidden), Ticker (news-ticker,
latest notifications), BadgePop. Today hero: ~3x P&L count-up, real cushion/DLL bars with $ and %, bulleted BLOCKED
list; Dashboard: "Net P&L, last 7 sessions" bars from /api/pnl/daily. Theme rules kept (blue/gold text, ▲/▼ + sign,
no mock data), prefers-reduced-motion = static, the 5 s refetch only tweens changed numbers. Shots + clips:
docs/results/final_mission/ui/hyperframes/. Commits c5d36ca, 521ce77. Branch only, not released.

## D226 (security audit 2026-12-08): fixes that change nothing until switched on
#7 desktop uvicorn trusts X-Forwarded-For only from 127.0.0.1 (tunnel visitors keep their own IP for the login limit;
LAN clients cannot spoof). #2 Ed25519 check of a `<zip>.sig` asset, inert while `updater.UPDATE_SIGNING_PUBLIC_KEY` is
empty (key + CI secret = owner decision, docs/results/final_mission/security/SIGNING_HOWTO.md). #5 add-on settings
AllowedAccounts (empty = all) and MaxOrdersPerAccountPerDay (0 = no cap) limit place_bracket only, never
flatten/cancel/modify_stop (zip rebuilt; reinstall the add-on to get them; try on Sim101 first). #6 Windows: .env
restricted to the user (grant first, inheritance removed only after, read check, /reset if unreadable; never blocks
startup). #4 opt-in `PAYTIENCE_BIND=local` (unset = 0.0.0.0 as today, the phone app needs it). Open: #1 separate
release distribution (Part B), #2 key, #3 thin client, #9 per-install dev secret. Commits 452cfe4..231b501.

## D227 (owner 2026-12-08 "Do everything", answering "should the check close a position Paytience doesn't know?")
The in-session reconcile (D223) now acts on a confirmed mismatch (same mismatch on two checks 30 s apart): a position
Paytience does not manage (UNEXPECTED, or SIZE beyond ours) → the account is flattened at once (protective exit,
never waits; tracked trades there wait in closing for their exit fills) + "Position mismatch … flattened" alert +
pause POSITION_MISMATCH. A phantom (MISSING: broker flat, we still track it) → the trade waits in closing and
retry_closing books it ("P&L unverified" after 60 s). A failed flatten alerts ("FLATTEN FAILED") and is retried on every
check until the account is flat, even though the pause disarmed it. Branch only until the next release.
- D228 (user 2026-12-08, Safety-page screenshot "Why is it saying its on?" → "Yes"): the Risk/Safety page card "Trading mode · Intraday ✓" was fixed text (always ticked, stale D55–D58 description, nothing read it). Replaced by a live "What runs now" card (frontend/src/components/WhatRunsNow.tsx) built only from existing queries: automation mode (/api/automation), real-money orders allowed or PAPER only (/api/live), strategy buttons ON + add-ons, size table, options ON with their sizes (/api/strategies toggles: fast-pass rows), and per account stage · paper/real · armed · paused reason (/api/dashboard). Display only, changes nothing. Tests: WhatRunsNow.test.tsx; Risk.devgate.test.tsx fixture given the real FastEval shape (it only passed by timing).
- D229 (user 2026-12-09: "Make sure trading agents are analyzing ongoing MNQ and MGC on advisory, it's showing QQQ"): TradingAgents is a stock-analysis tool, so it keeps reading each futures market through its ETF proxy (MNQ via QQQ, MGC via GLD; plan yaml `bias_proxy`, unchanged; ledger stays per proxy). Bug fixed: with the MGC add-on ON ("Also trade MGC", `strategy.mgc_noise_candace`) MGC was never advised, because the advisory runs only counted markets whose own switch is ON (MGC's is OFF; the add-on has its own). `bias.service.proxies` and `bias.ar_pre_session.markets` now include MGC/GLD while the add-on is ON. Advice stays advisory only (D176). UI: Today and Dashboard bias lines read "MNQ (read via QQQ)" / "MGC (read via GLD)" (frontend/src/lib/market.ts). Tests: test_ai_duo.py::test_mgc_addon_gets_an_ai_call_even_when_the_market_switch_is_off, market.test.ts.
- D230 (user 2026-12-09: "If my qwen needs funds tell me"): an LLM error that means the provider account is out of credit (DashScope "Arrearage", insufficient_quota/balance, 402, quota exceeded, billing) now reads "<provider> account needs funds: add credit in the provider console, then the next run retries" in the bias notification / advice text, checked before the model-denied explanation (Arrearage also says "Access denied"). Advice stays advisory (D176): no trade is blocked. connections/registry.explain_llm_error; tests/unit/test_llm_funds_error.py.

## D231 (owner 2026-12-09 "Fancier 3d … max intensity max creativity on u.i", "put the full options back on mobile"): 3D UI
UI only, no engine/risk/rule change. Branch phase-ui-3d. Three.js 0.169.0 in a lazy `worldEngine` chunk (126 KB gz; main
bundle +4.7 KB gz). `motion/fx.ts` tier on `<html data-fx>`: full | phone (900 particles, 30 fps, no blur) | static
(reduced motion, Motion OFF toggle on Settings + More sheet, no WebGL, Data Saver → CSS poster, three never loaded).
World3D shader particles + bloom; vault core driven ONLY by the values TodayHero already shows (MLL room, DLL left, eval
progress, ready/blocked; unknown = neutral pose, never mock data); Orbit3D rings; View Transitions page flips; holographic
tiles (pointer / opt-in phone gyro, sheen only, numbers never move); 3D dock, chart depth, modals recede. Safety surfaces
(kill switch, order ticket, attestation, inputs, safety tiles) stay flat with no tilt. Phones: full nav strip + all header
chips again, 44 px targets. Text colours stay blue/gold. Not built: phone header compact on scroll, blur on ::before.
e2e: 9 failures exist identically on the base branch (suite stale vs dev-gated pages D195/D200) — not caused by D231 (was D228 on phase-ui-3d; renumbered on merge — D228 here = the "What runs now" card).

## D232 (owner 2026-12-10 "Do It"): a P&L blip no longer parks the account
No live P&L: no entry can be sized on the account from the first second (unchanged). It pauses NO_LIVE_PNL only after 60 s
without P&L (`NO_PNL_PAUSE_S`). That pause lifts itself once P&L is back AND broker positions match ours, restoring the
previous armed state, with a notification. Not after a restart, not once the owner arms/disarms/resumes the account, and
never for any other pause reason. The kill switch and DLL checks run before the resume.

## D233 (owner 2026-12-10: TradingAgents bias runs all failed "Access to model denied")
Cause found: the key saved was a workspace key (`sk-ws-…`), which only works on its own workspace address, and Save & Test only
listed models ("connected") without ever calling the chosen model. Fixes (no rule, risk or trading change): (1) optional
"Qwen base URL" field on the TradingAgents and Vibe-Trading cards (`qwen_base_url`, limited to https on aliyuncs.com /
alibabacloud.com so a key cannot go to another host; falls back to PAYTIENCE_QWEN_BASE_URL then the general international address);
(2) Save & Test now asks each chosen Qwen model for ONE token, so a denial shows at save time with its HTTP code and model name;
(3) the Today bias card shows only the latest run per market, a "Show full log" drop-down, the failure reason on the card and the
outcome of "Run now". TradingAgents stays advice only (D176).

## D234 (owner 2026-12-11, option "A"): every launch installs the NEWEST TradingAgents of the Python release line
Decision: at every app launch (start.py and the desktop app) the TradingAgents venv is brought to the tip of branch `0.7.x`
of TauricResearch/TradingAgents (`bias.track_branch` in every plan yaml; `bias.pinned_version` stays as the reference line,
major.minor 0.7). No manual approval step, no rollback copies. The fixed v0.7.1 pin (TA_TAG / TA_COMMIT) is gone from both
launchers (the Makefile `make tradingagents` dev target keeps its pin).
Why not v1.x: upstream v1.0.x is a TypeScript/Bun rewrite with no Python package (no TradingAgentsGraph / propagate), so
`ta_runner.py` cannot use it. We never follow tags; the Python line continues only on branch 0.7.x (tip 9fa1196 = v0.7.1 + a
README commit, code identical today). Connections no longer suggests v1.x: it shows the branch tip, and says v1.x is a different
product. The Connections test accepts any installed version on the same major.minor line as `pinned_version` and shows the commit.
How (`backend/app/bias/ta_updater.py`, stdlib only, called by both launchers): `git ls-remote` (or the GitHub API when git is
missing, desktop) resolves the tip; the marker `.venv-ta/.paytience_ta_commit` records what is installed; same commit = no work;
otherwise that exact commit is fetched (git, or the source archive of the commit), a STAGING venv is built, `pip install` runs with
a scrubbed environment (allowlist: PATH, temp/home/profile dirs, locale, proxy and CA variables; never PAYTIENCE_* or *_API_KEY),
a keyless smoke check must find `TradingAgentsGraph.propagate` and a version on the tracked line, and only then the staging
venv replaces `.venv-ta` (checked once more at its final place; the previous venv is kept only for the seconds of the swap).
Failure (no network, no git, pip or smoke error, wrong line): the installed version stays, a status file
(`.paytience_ta_status.json` next to the venv: installed commit/version, latest seen commit, last attempt, last error) records
it, the launch continues, the Connections TradingAgents card shows the error (gold text), and one "TradingAgents auto-update
failed" notification goes to the header alerts per failed attempt. App start is never blocked or aborted by this.
Security fix in the same change (existing bug): the TradingAgents (and Vibe-Trading) subprocess used a DENYLIST (`*_API_KEY`), so
PAYTIENCE_MASTER_KEY, the webhook secret and every other PAYTIENCE_* value reached it (the desktop launcher loads .env into the
environment). Both now get an ALLOWLIST plus only the explicit run env (the one LLM key, TRADINGAGENTS_*, DASHSCOPE_*).
Accepted risk (owner choice): new upstream commits of that branch run unreviewed as the OS user at install time and on each bias
run; the staging venv, keyless smoke check and scrubbed env limit recoverability and key exposure, not what code can read in
files the same user may read. TradingAgents stays advice only (D176); no trading, risk, engine, management or phase code changed.

## D235 (owner 2026-12-13: faster, stronger connection, millisecond-level visibility)
No trading, risk, engine, management, phase, entry/exit or Lucid rule logic changed. Webhook freshness limits
(`heartbeat_max_age_s` 30, `event_max_age_s` 90, `max_future_skew_s`) are untouched on purpose: they stop trading on old prices.
- SQLite (`db.make_engine`): `timeout=30` + `PRAGMA busy_timeout=30000`, WAL kept: a writer waits up to 30 s for a busy lock instead of
  failing after 5 s (a TradingAgents run once held the write lock and broke webhooks/logins). `synchronous=NORMAL` was deliberately
  NOT added: in WAL it cannot corrupt, but the last committed transactions (a fill or trade row) can be lost on power loss / OS crash;
  not acceptable for a live-money ledger. Test: tests/test_db_busy.py (second connection waits ~1 s, then writes).
- Latency (`app/monitor/latency.py`, stdlib, monotonic clock, 300-sample window, p50/p95/max/last ms, observation only):
  webhook_ack_ms (receive -> response returned), webhook_db_ms (ingest write), webhook_process_ms (background processing),
  bar_lag_ms (bar close -> received), signal_to_order_ms (Controller.execute), place_bracket_ms (router), broker_http_ms (each
  CrossTrade round trip). GET /api/monitor/latency (login required) + "Connection speed" card on Connections ("no samples yet" when
  empty; gold `slow` badge when p95 > `monitor.latency_warn_ms`, 1000, added to all 9 plan yamls in place + `MonitorCfg`).
  Synthetic (no network, TestClient, in-process): webhook ack p50 1.8 ms, p95 2.5 ms, max 3.6 ms over 25 heartbeats. Real
  TradingView / broker latency cannot be measured without them; the card shows it live.
- HTTP: the one shared `app.state.http` client now has connect timeout 5 s (read/write/pool = `http_timeout_s`) and a bounded
  keep-alive pool (50 / 20 keep-alive, 30 s expiry). No transport retries on it (the CrossTrade adapter shares it: an order call is never
  re-sent). Only idempotent GET retries: new `app/http_retry.get_with_retry` (2 retries, connect/read-timeout/protocol errors only,
  jittered backoff) used by the calendar fetch. Left alone: CrossTrade `_req` (UnconfirmedError rules), connection testers, updater,
  clock sync (share the client; clock sync already multi-host), TradingAgents/Trading-R1 loopback client (per run, localhost),
  backtest ASGI client, AnkhReflect (WebSocket, no httpx). http2 not added (h2 not a dependency).
- Webhook hot path: already ack-first (the response is returned, then `BackgroundTasks` runs processing). The ack path does ONE
  commit (event + bar together). Deferring it would risk losing an accepted event on a crash (recovery replays from the stored row),
  so nothing was deferred.
- UI socket: backoff 0.5 s doubling, jitter 50-100 %, cap 10 s; ping every 5 s, server answers "pong", no frame for 15 s -> socket
  closed + reconnect (half-open detected in 15-20 s); all queries are refetched after a reconnect; header live/reconnecting kept.

## D236 (owner 2026-12-14 "Remove the rule that it has to be paper before tested")
The AnkhReflect-specific wait (D194: accounts stay PAPER until the NinjaTrader add-on passes the Sim tests A4; spec phase A5, Connections
card step 4) is removed. Code never enforced it (`_bridge_connected` only needs the add-on connected); the card text and spec now say so.
NOT changed (non-negotiable 5): the Settings live toggle, the typed phrase "I ACCEPT LIVE RISK", the Live-Readiness Checklist
(paper sessions, pre-flight, VERIFY values, broker read-back) and exactly-one-bridge. The add-on's own tests still exist under addon/AnkhReflect/Tests.

## D237 (owner 2026-12-14 "auto AnkhReflect install software ... test by itself")
Built (addon/ and docs only; no trading, risk, engine, phase or Lucid rule code touched):
- `addon/AnkhReflect/setup/Install-AnkhReflect.ps1` (+ `Setup-AnkhReflect.cmd`, `Test-Install.ps1`, `settings.sample.json`): Windows PowerShell 5.1,
  no admin, idempotent. Steps: 1 preflight, 2 address (https/wss/bare host -> `wss://host/api/ankh/ws`, `ws://` localhost only, GET /api/health),
  3 pairing secret (paste hidden / `-SecretFromEnv NAME` / generate 48 chars shown once; min 32), 4 copy Core+NT8 (old copy moved OUTSIDE Custom),
  5 references (none needed), 6 `settings.json` (enabled=true, autoSelfTestOnStart=true), 7 restart prompt, 8 compile check, 9 "Connected to Paytience"
  log line, 10 self-test result file, 11 redacted diagnostics zip on the Desktop. Contract for the Paytience desktop button: `-NonInteractive`,
  `-ServerUrl`, `-SecretFromEnv` (never an argument), `-NtRoot`, `-DryRun`; output `STEP <n> <name> <PASS|FAIL|INFO|WAIT> <msg>` + `RESULT <PASS|FAIL> <msg>`;
  exit 0 / 1 / 2 (NinjaTrader not found or never started). Sources are found relative to the script (repo, zip or packaged app folder).
- Add-on: `Core/SettingsFile.cs` (settings.json format, pure, unit-tested incl. the installer's sample file), `Core/AutoSelfTest.cs` + `autoSelfTestOnStart`
  (default false; installer sets true) and `selfTestedVersion`: on the first start of a NEW add-on version the Sim self-test runs by itself on
  Playback101 / Sim101 / another `Sim*` account only, after waiting (worker thread, never blocks startup) for a Sim account + MNQ price; skipped and NOT
  recorded when none/not flat; the Paytience link is off during the run and re-applied; same result file `AnkhReflect-selftest-<stamp>.txt`. Version 0.2.0.
- DPAPI now by `crypt32.dll` P/Invoke (`DpapiNative` in NtBroker.cs, same blob as `ProtectedData` CurrentUser, entropy `AnkhReflect/v1`): the add-on needs NO
  System.Security reference, so nothing in NinjaTrader's csproj/Config.xml is edited (NinjaTrader owns and rewrites them).
- Docs: README "A4 one-click test" = run Setup-AnkhReflect.cmd; `TROUBLESHOOTING.md` (new NinjaTrader without Connections > Configure: Tools > Options > General
  Multi-provider per NinjaTrader staff forum replies, sources vs guesses separated); D236 (owner removed the AnkhReflect-only paper wait) noted, the general
  Live-Readiness Checklist stays. Zip `addon/dist/AnkhReflect-addon.zip` rebuilt.
Safety kept: Sim accounts only for the self-test (`SelfTestRunner.AccountAllowed`, tested); no password ever stored or asked by the script (Tradovate/Lucid login is typed
into NinjaTrader); pairing secret never printed/logged/in settings in clear (DPAPI CurrentUser, redacted from the diagnostics zip, never a command-line argument);
`ws://` only for localhost; non-Windows test branch can never run on Windows; no new live path, non-negotiable 5 unchanged.
Verified here: 66 C# tests, NT8check build (net48, C# 7.3), interop 27/27. NOT verified here (no Windows, no NinjaTrader, no PowerShell in the container, so the
.ps1 files were never parsed or run): VERIFY on PC list = run `Test-Install.ps1` first; PS 5.1 syntax of both scripts; DPAPI blob written by PowerShell
`ProtectedData` is read by the add-on's `crypt32` P/Invoke (same user) and the reverse; P/Invoke struct/flags; NinjaTrader compiles new files at startup (else F5);
`NinjaTrader.Custom.dll` location and the string-heap scan for the type names; `ankhreflect.log` timestamp parsing; `Documents\NinjaTrader 8` detection incl. OneDrive;
`NinjaTrader` process name; account/price access from a worker thread (auto self-test), 20 s start delay enough; self-test steps themselves (A4); the Multi-provider fix.

## D238 (Opus overseer review of D235, 2026-12-14): fixes to the speed release
R1 DB lock wait 30 s -> 3 s (the event loop shares those connections: a long wait froze webhook acks, AnkhReflect reads, kill switch);
R2 STALE_AT_EXECUTE: the bar's age is re-checked against the existing heartbeat/event limits right before an automatic execute
(tighten-only); R3 ws.ts: a late (hidden-tab) timer tick is not judged as a dead socket; R6 CrossTrade: ReadError / WriteError /
RemoteProtocolError on an order mutation are UNCONFIRMED (not "known not done"); ConnectError stays a plain failure.
Open from the review (docs/results/connection_review/opus_overseer.md): wake on each fill, one snapshot per account, faster stop
read-back, app->add-on ping + instanceId takeover, per-client UI queues, self-test only when flat (add-on), OCO/standing-orders (owner decisions).
## D239 — One-tap AnkhReflect install & self-test (2026-12-14, owner request)
What: Connections → Developer options (only while developer mode is unlocked) gets the button "Install & test AnkhReflect on this PC".
`POST /api/dev/ankhreflect/setup` (dev token + login + CSRF; 409 while running; 400 when not Windows, setup files missing, or CrossTrade
is saved) runs `addon/AnkhReflect/setup/Install-AnkhReflect.ps1 -NonInteractive -ServerUrl ws://127.0.0.1:<own port>/api/ankh/ws
-SecretFromEnv ANKH_SECRET` once in the background (20 min hard limit); `GET .../setup/status` returns state, STEP badges, RESULT and the
last 200 lines (polled every 2 s). Code: backend/app/api/ankh_setup.py, frontend/src/components/AnkhSetup.tsx; the desktop bundle ships
addon/AnkhReflect Core, NT8, setup and README (desktop/paytience.spec; no Tests/interop/NT8check).
Why: the owner is a non-technical trader; one click with a clear PASS/FAIL replaces the manual install.
Safety: gated by the existing developer lock (no new password); if no pairing secret is saved, 48 random characters are generated and saved
through the normal encrypted credential path; the secret reaches the script ONLY via the ANKH_SECRET env var in a scrubbed (allowlisted)
environment, is never returned or logged, and is redacted from all stored output; localhost only; the self-test is Sim-only; start/finish
audited; no live gate, risk rule or bridge rule (D194 one bridge) changed. UNVERIFIED on a real Windows/NinjaTrader PC (tested with a fake
installer that speaks the STEP/RESULT contract).
D238 addendum (owner 2026-12-14): after a run finishes (PASS or FAIL) the card shows "Copy pairing secret": `POST /api/dev/ankhreflect/setup/secret`
(dev token + login + CSRF; 409 before a run has finished) copies the saved secret straight to the clipboard; it is never displayed on the page and every copy is audited (dev.ankh_secret_copied).

## D240 (review R5, 2026-12-14): the add-on's automatic self-test only runs when it is quiet
`AutoSelfTest` now skips (version NOT recorded, link never touched) on weekdays 06:00-17:00 ET and when any non-Sim account has an open
position, a working order, or cannot be read; the NinjaTrader layer ALWAYS re-applies the Paytience link in a `finally` if the test
switched it off (also after an exception or cancel). Tests: 69 add-on tests, NT8 stub build, interop 27/27. VERIFY on PC unchanged (D237).

## D241 (review items 1-3, 2026-12-14, owner "1-6"): faster live path
Live fills are event-driven: `RoutingAdapter.fill_event` wakes `fills_loop` at once; the 2 s poll stays only as a backstop.
`Controller.open_positions` reads ONE AnkhReflect snapshot per call (`shared_snapshot`, a per-task memo), so N reads instead of N² per
signal; the hedge lock is still re-read on every account check, plus the inflight set. `modify_stop` polls the read-back about every
120 ms up to the same 1 s limit and accepts only when the new stop shows; failure handling unchanged. Tests: test_connection_speedups.py.

## D242 (review item 4, 2026-12-14): the app pings the AnkhReflect add-on
The app sends `{"type":"ping","t"}` every 5 s; the add-on answers pong; the round trip is `addon_rtt_ms` (observation only, shown in
ankh status and the latency board). `AnkhLink.stale_s` tightened 30 → 15 s. The add-on aborts and reconnects after 15 s with no frame
received, but ONLY once the app has pinged on that connection (an older app never pings, so mixed versions cannot cause a reconnect
every 15 s); reconnect backoff has ±20 % jitter; 4401/4403/4409 stay final. Tests: 75 add-on tests, NT8 stub build, interop 27/27.

## D243 (review item 10 part, 2026-12-14): Discord alerts + restart watchdog
Discord alerts reuse the notify hub (`EventBus.forward`) and the encrypted "Discord (notifications)" connection: OFF until the owner saves
a webhook; fire-and-forget (5 s timeout, daemon thread), never blocks trading, rate-limited per title (600 s), URL never logged. Sent:
every error notification plus pause, kill switch, broker, restart and add-on outage (> 60 s down on weekdays 06:00-17:00 New York;
threshold/window/tz in Settings). The desktop launcher restarts the server after an exception crash (backoff 2/5/15/30/60 s, gives up
after > 5 crashes in 600 s); each restart is a fresh create_app, so the app comes back PAPER, paused and disarmed (never auto-resumes)
and sends "Paytience restarted after a crash". A hard process kill is not restarted (would need an OS service). NinjaTrader is not
restarted; only the outage alert covers it.

## D244 (review items: duplicate check, order status, leftover stops; 2026-12-14)
- Duplicate refusal survives a restart: the add-on refuses `place_bracket` when `AR-<clOrdId>-E` is in the account's orders or today's
  executions.
- `order_status` is READ-ONLY (no mutex), used only AFTER the emergency flatten of an unconfirmed bracket, for the log and the notice
  text. It never skips the flatten, resumes a pause or resends; it gives up after 2 s so the orphan mark is never delayed.
- Leftover sweep: NinjaTrader simulates OCO on the PC, so a stop can outlive its filled target at the broker. On every connect and every
  watchdog pass (last, after the lost-signal check; one sweep at a time), `AR-…-S/-T` orders on an instrument the account is FLAT in,
  seen in two snapshots 2 s apart, are cancelled. `cancel_order` allows this one case; the add-on re-checks flat itself and refuses
  otherwise. Sim and live alike. Every outcome is an error notice; a failed cancel is re-read before it is called "NOT cancelled";
  a sweep failure blocks nothing. Sim test steps: docs/ANKHREFLECT_OCO_TEST.md.

## D245 (more connection speed-ups, 2026-12-14)
- Instant reconnect: hello carries `instanceId`; the same add-on process replaces its old socket at once (old one closed 4410,
  retryable). A different add-on still gets 4409; right after its own drop the add-on retries that 10 × 2 s (covers the 15 s stale).
- Add-on: Nagle off; one outbound FIFO writer (fills never dropped, overflow aborts the socket; P&L coalesced); history sorted, kept
  ≤ 24 h / ≤ 2000 fills, sent in chunks of ≤ 200 (`part`/`last`). The app merges chunks; an overflow closes 1009 and never delivers
  partial history. Oversized frames close 1009 (notice at most every 10 min).
- App: a command send is bounded by the call timeout; a failed or cut-off send closes the socket (1011). UI hub: per-client queue +
  writer, 1 s send limit, slow or dead tabs are dropped instead of slowing the others.
- README: use `ws://127.0.0.1:<port>/api/ankh/ws` when the app and NinjaTrader are on the same PC.
- Skipped: moving more DB writes off the main loop. There is one shared engine, `_mark_processed` already runs in the threadpool, and the
  rest (`_commit`, on_bar) are not safe to move without a wider change.

## D246 (first PC run fixes, 2026-12-14)
His first one-tap run: compile and connect PASSED, the self-test stopped with "no market price for MNQ 03-27" on Playback101 (roll week:
the playback data has MNQ 12-26). Fixes: the self-test tries the front month, then the month it rolled from until that one expires, and
uses the first with a price; `LastPrice` subscribes to market data (AddOn `new MarketData(instrument)` + `Update`, released after) since
`Instrument.MarketData` is empty for an instrument no chart has open; a Playback fill timeout says Playback must be PLAYING. Setup starts
NinjaTrader itself when it is closed (it never closes an open NinjaTrader: it may hold a live connection, and only a start or F5 compiles).
The app's button text says to close NinjaTrader first and connect Simulated Data Feed. VERIFY on PC.


## D247 (app update blocked by NinjaTrader, 2026-12-15)
- Cause: the AnkhReflect setup ran PowerShell with the app's cwd (inside `_internal`), and NinjaTrader started by it inherited that folder, so the update .bat could not move `_internal` and rolled back with no reason shown.
- Fix: setup runs with cwd = the temp folder; the script starts NinjaTrader with its own bin folder as working directory.
- The .bat now writes "app files were in use. Close NinjaTrader…" when `_internal` will not move; `/api/updates` returns the last 6 lines of update.log (`failed_log`) and the update wall shows the failure and what to close.
- Updates that start from an older build still use that build's .bat: for those, close NinjaTrader before tapping Install.

## D248 (readiness row is ngrok, 2026-12-15)
- User asked to take the "Public HTTPS URL for TradingView" row off and show ngrok instead. The row (id `public_url`, still optional per D178) is now "ngrok (permanent webhook)": Running + URL when ngrok runs; "Not needed" when an own domain / own tunnel is in use; otherwise "Not running" with the reason, and a note when the temporary Cloudflare link is the fallback.

## D249 (connections badge + webhook timing, 2026-12-15)
- Header "Connections x/y" counts required cards plus optional cards that were set up; an optional card never set up is not "missing", and the alternatives of a working route (AnkhReflect vs CrossTrade/Tradovate, ngrok vs own tunnel) are not counted. The badge links to Connections and names what is not connected.
- Webhook processing is now split on the Connection speed card: waiting for the same chart (lock), strategy check, and exits/stops/feed check. Order sending stays on its own row. Speed-up waits for these real numbers from his PC.

## D250 (user 2026-12-25; code comments say D247): Order Flow = 5-minute AR Model v2 (UNVERIFIED)
Refined from the teacher's 5 videos; details and size table in docs/results/ar_model_v2/REFINEMENTS.md. Supersedes the D101
1-minute confirmation and removes D110 (AMT+), D111 (ATR zones) and D150 (IMRE auction); old saved keys are ignored.
Location = any one of fib 0.705-0.886 / outside value / key level. No entries after 11:00 ET; max 4 a day (MNQ + MGC),
which raises the account day limit from 3 for ORDER_FLOW only; 2 losses in a row still stop. max stop 240 ticks MNQ, 120 MGC. Micros
25K/50K/100K/150K = 1/2/3/4; 25K gets a new $250 per-trade cap, other caps unchanged. Pro plans turn the Order Flow trail ON
(break-even at +0.5R). No backtest; no claim of an edge.

## D251 (user 2026-12-25; code comments say D248): Order Flow per-trade loss caps 150/250/375/500 (25K-150K); Pine option to time the entry on 1-minute candles (off, UNVERIFIED).

## D252 (user 2026-12-25): Order Flow is the MAIN strategy, TradingAgents the second; Vibe-Trading removed
Vibe-Trading is gone (code, connection, installers, UI); TradingAgents is the only AI source. Old saved settings, credentials and ledger labels that name it are ignored.
The strategy.ai_duo button is now "TradingAgents": side, entry zone, stop and target come only from its research setup (MNQ via QQQ with the futures price in the prompt, MGC via GLD); levels more than 3 % from the live price are refused (SETUP_PRICE_MISMATCH). No VWAP fallback, no second opinion, 1 micro, one trade per market per day, default OFF, UNVERIFIED. The "AI only" button is retired.
Order Flow is ON by default and NOISE/CANDACE OFF, with a one-time startup migration for existing installs (a saved NOISE preset is cleared). The afternoon fade opens trades only while NOISE is on. The user explicitly accepted real-money risk: paper_only is false for order_flow_cfg and ai_duo_cfg; every live gate (live switch, typed phrase, readiness, DLL/MLL, loss caps, news, hedge lock) is unchanged.
Order Flow per-trade loss caps cut 25 %: 112/187/281/375 (25K-150K). A lower daily trade limit set by the user is never raised. A stored advisor skip of the removed ORDER_FLOW_AUCTION is dropped on load. Pine: LVN profile spreads each bar's volume over its range; the 1-minute timing uses the same 0.886 invalidation. No backtest; no claim of an edge.

## D253 (user 2026-12-28): Order Flow sizes, A+ setups, 4-hour rule, real footprint page
Sizes (user, final 2026-12-28): the dollars size the trade. Contracts = floor(cap / risk of one micro at this trade's stop), never above a micro ceiling. Normal (default), standard / A+: 100K $175 / $225, at most 5 micros; 50K $116 / $150, 3; 150K $262 / $337, 7; 25K $58 / $75, 1 (D115 keeps every 25K plan at 1 micro). The dollars are the same share of each plan's max loss limit (5.83 % / 7.5 %). Before this the micros were fixed at 2 / 3 (100K), so a tight stop risked only about $79. All account checks still only shrink or skip.
Fast (`order_flow_cfg.fast`, switch `fast_on` on the Order Flow card, default OFF, asks before turning on): twice the dollars, 100K $350 / $450 at most 10 micros; 50K $233 / $300, 5; 150K $525 / $675, 15; 25K $116 / $150, 1. EVAL accounts only (`size_row(grade, stage)`): FUNDED and LIVE always trade Normal. User chose "start on Normal, Fast on the same card" and the 10-micro ceiling. Replay and odds: docs/results/ar_model_v2/REFINEMENTS.md "Normal and Fast". UNVERIFIED.
A+ (`order_flow_cfg.a_plus`, engine/order_flow.grade) is OUR definition, UNVERIFIED: the teacher grades his own execution (A/B/C game), never setups. All of: real delta; 1h structure with the trade; 4h not against it; 2 of 3 locations (fib 0.705-0.886, outside value, key level); room left on the path; absorption or delta flip. Anything unknown = standard size.
Entry timing: the Pine option `entry1m` is now ON by default. The 5m candle still confirms; the entry is the first finished minute of the next 1-2 candles that pulls back into the low-volume level and turns with delta. Source: his video "How I Find The BEST Entries With Orderflow" (6:00, 15:00) - "the next candle immediately pulls back and the moment it begins to flip"; a later entry with the same stop is his "entry C, too late". Replay 09:30-15:30 on the same confirmations (ESTIMATED delta, 1 micro, costs): 5m close 9 trades -$290, flip 32 trades +$492; 09:30-11:00: 2 trades -$203 against 14 trades +$276, but without its two best trades the morning result is -$116. UNVERIFIED. A resting limit order at the level was rejected: gold lost and it has no order-flow confirmation. New in both timings: price through the absorption before the entry cancels the setup.
Entry hours (user 2026-12-28: "Implement whatever made this happen", the +$492 replay): Order Flow gets its own hours
`order_flow_cfg.entry_windows` 09:30-15:30 ET (the replay's hours, MNQ + MGC), lunch included, also the first five minutes that D10 keeps closed for the others, and `entry_cutoff` 15:30 (was 11:00). Every other strategy keeps `internal.windows`; news, early close, daily loss, 2 losses in a row and max 4 a day are unchanged. UNVERIFIED and beyond the teacher, who stops about 90 minutes after the open: the gain is 7 wins out of 7 between 11:30 and 13:30 (+$364); 13:30-15:30 lost $57 on 10. With the day limits applied: to 11:00 13 trades +$142, to 15:30 30 trades +$301 (1 micro). Revert = the two yaml lines.
London session (user 2026-12-28: "Implement"): LIVE, `order_flow_cfg.london` 03:00-09:30 ET, MGC and (added the same night) MNQ, same rules, sizes, stops, exits and shared day limits (max 4, 2 losses in a row). ON / OFF button on the Order Flow card (`london.enabled`, default ON). UNVERIFIED and not the teacher's hours: gold alone 17 trades, 7 wins, +$121, +0.16 +- 0.25R; MNQ was added after comparing several variants on the same 39 sessions, so expect less live. The PC, the app, the arming and the session attestation must be on overnight.
Size after losses (user: "adjust only every 1100$ worth of loss till -500 is only left"): `loss_step_usd` = one step smaller per full step lost from the max loss limit, never under 1 micro (25K $366, 50K $733, 100K $1,100, 150K $1,650). The limit holds 3 steps, each worth a third of what this trade would be: 3 micros go 3, 2, 1 and 10 go 10, 6, 3 ("one micro less" would mean nothing at 10). It replaces the 50 % brake for ORDER_FLOW only. `stop_cushion_usd` = no new Order Flow trade with less left (100K $500, 150K $750; 25K and 50K stay at the $500 pause rule of section 9, not scaled down). Before, Order Flow stopped at the plan's `pause_below_risk_base`. All other checks still only shrink or skip.
Exits unchanged (user: nothing may change the +$586 / +$810 results): break-even +0.5R, 5m trail, 2R. Taking half off is NOT live and is not the teacher's rule (checked in the full audio); the Lab only measures it.
Order Flow Lab (`lab/order_flow.py`, GET /api/lab/order-flow, Lab page): read-only. Follows every finished signal on the recorded 1-minute bars, compares winners and losers by market, side, session, hour, setup, grade, 4h trend and environment, and by every PAIR of those, the skipped signals by reason, and five exit plans on the same trades. It runs by itself every weekday after 17:15 ET (`main._order_flow_patterns`) and alerts once per new pattern, losing or winning. A finding needs 20 trades, 10 sessions and 2 standard errors (pairs 3, because there are many). It never changes a trade: a finding can only become a proposal the owner decides on (section 17).
`ar.htf_filter` (switch, OFF): no trade against the closed 4h structure (OF_HTF_AGAINST). With the flip entry it cut measured profit (+$492 to +$285; morning +$276 to +$252), so by the D153 user rule it does not block; a 4h against the trade can never be A+.
`max_risk_usd` keeps its old value: it also counts a position already open (MAIN + ORDER FLOW), and lowering it blocked that option. One trade is capped by `max_loss_usd` / `a_plus.max_loss_usd`.
Pro 100K: `require_real_delta` ON, so a signal built on estimated volume is refused (OF_DELTA_ESTIMATED).
Real footprint: the script sends a FOOTPRINT webhook (buy / sell volume per price of the current 5m bar) once a minute and at the close. The app stores it as an event and shows it on the Order Flow page; it never reaches market state, signals or orders. Bars without one are labelled ESTIMATED. This is TradingView's footprint, not a raw tick stream (TradingView cannot send one). Install order: app first, then the script and both alerts.
Not changed because it is unproven or needs data we do not have: gamma levels, target at the nearest key level, different rules per environment.

## D254 (user 2026-12-28): untraded Order Flow signals free the market; publish by tag
- An Order Flow signal that never became a trade (automation off, account not armed, refused by a check) counts as an open position for 5 minutes only. Approvals live 90 s and a trade is booked with its order. A booked open trade keeps the market locked as before. Found live: MGC 03:56 ET signal with automation OFF blocked gold until the 16:00 flat. It still counts toward the daily cap.
- `desktop.yml`: a `publish-*` tag builds and publishes to the Update button (manual run still works). Release rules unchanged: account disarmed, no open trade, outside 06:40-16:45 ET.

## D255 (user 2026-12-28 "stick to the guy's rules", "only add"): the Lab proves Creamer's rules on the REAL footprint
Read-only addition; no entry, size, stop, exit, limit or check changed. The Order Flow Lab now labels every signal with what the REAL
TradingView footprint of its closed confirmation candle showed (most volume at the extreme, trapped side attacked, net delta share) and
with how many of Creamer's five conditions it met: 1h with it and 4h not against it, fib 0.705-0.886, outside value, first 90
minutes of New York, real absorption. MNQ signals are also split at 20,000 contracts in the 5-minute candle (his
low-participation limit, read on NQ, so the MNQ limit may differ). Two more exits are measured: 1R target, and no break-even / no trail. The normal finding limits apply (20 trades, 10
sessions, 2 standard errors). Signals without a stored footprint get no footprint label. Sources, differences from his rules and the 5-year
estimated test: docs/results/ar_model_v2/CREAMER_CHECK.md.

## D256 (user 2026-12-28 "build 1-7 ... as long as nothing live changes"): Creamer's own exits and ideas, measured in the Lab
Read-only addition (`lab/creamer.py`); no entry, size, stop, exit, limit, check, Pine script or setting changed, and no trading code imports it (tested).
The Order Flow Lab now shows, on exactly the same taken signals and beside the live result: break-even once price takes the last closed 5-minute
candle, break-even at +25 points (gold +5, OURS), a trail behind the 5-minute point of control (real footprint), and a target at the next key level
at least 1R away (prior New York high / low / value area / POC, overnight and today's high / low; the 1R floor is OURS). An exit is only compared on
signals that have its data. New labels: value migration of the two prior New York sessions, and whether the absorption candle's point of control sat
in the wick on the trapped side. New table: the two-candle stacked-imbalance continuation on the stored real footprints with both stops he names,
without checking context. Its numbers never create a finding. The two new labels can create findings under the normal limits (20 trades, 10 sessions, 2 standard errors).
Gamma (user: "if there's free ways ... automatically then yes add 4"): once a weekday in the nightly job after 17:15 ET the app reads one public
address (flashalpha.com, QQQ summary, no key, personal use allowed by its terms, nothing about the user is sent) and keeps gamma flip, call wall and
put wall as setting `lab.gamma`. Without a key it answers with the newest snapshot taken before today, and a later one is refused, so a label never
uses hindsight. QQQ levels become MNQ prices with the ratio of the two at the same minute; no price at that minute = no label. Gold gets no gamma label.
These are the day before's levels, not the live 0DTE levels Creamer watches. Cboe's own delayed data was not used: its site forbids automatic
extraction. If the read fails, the user gets one info note and the label is missing for that day.
Not built: big trades, opening range and fair value gaps (not in the user's five videos).
The 20,000-contract label of D255 has no source in the videos: kept as a label, marked unsourced. Study: docs/results/ar_model_v2/CREAMER_FULL.md.
## D257 (user 2026-12-28 "Build", "still have another toggle for just his regular trading times"): no gold in London, Creamer's hours switch
Two switches on the Order Flow card. They only ever take entry hours away; sizes, stops, exits, limits and checks are unchanged.
- `order_flow_cfg.london.gold`, now false in every plan: MGC enters 09:30-15:30 ET only. MNQ keeps London 03:00-09:30.
- `order_flow_cfg.his_hours`, default OFF: both markets enter only in `his_window` 09:30-11:00 ET, London is paused while it is on.
Why gold: replay of the 39 stored sessions (Oct 26 - Dec 28, ESTIMATED delta, 100K $175 / $225, costs included). London gold 15 trades -$416, and its
losses used up the shared day limits (4 trades, 2 losses in a row).

| Setup | Trades | Net $ | Max drawdown | Fast: net / drawdown | Fast: pass in 14 weeks, edge as measured / half |
|---|---|---|---|---|---|
| London with gold (D253) | 59 | +1,162 | 715 | +2,466 / 1,551 | 36 % / 17 % |
| London without gold (now) | 58 | +2,189 | 765 | +4,532 / 1,804 | 76 % / 31 % |
| Creamer's hours only | 14 | +535 | 453 | +1,111 / 1,018 | 3 % / 1 % |

Found after comparing several versions on the same trades, so the numbers flatter it; about 540 of the gain is one day (Dec 28).
Check on a month it was not chosen from (Sep 24 - Oct 25, coarser 5-minute bars): 26 trades +436 without London gold, 38 trades +238 with it. Gold in
London Sep 24 - Nov 22: 23 trades, -0.08 +- 0.17R. Same direction, about half the size, not proof. The weakness of 07:00-09:30 seen in the 39 sessions
did NOT repeat for gold, so nothing was built on it.
UNVERIFIED. The 5-year test of the New York rules on estimated delta loses (CREAMER_CHECK.md), so no edge is shown yet.

## D260 (user 2026-12-25 and 2026-12-29): The Vault, a 3D Dashboard and grouped menu
- User asked for a 3D UI upgrade built on the existing look with React Three Fiber, drei, Magic UI and Motion Primitives, then "more fanciness", shipped in the next update. Dashboard + menu of the owner app only; other pages and the members' app wait for his word.
- Each account is a tower: height = drawdown room, fill = daily loss left, ring = eval target; front bars = closed trades of the last 24 h. Every value is also text on the account cards. Unknown data is a dash and an empty outline, never zero.
- Dashboard shows one account at a time (default: the armed account with least room). "Needs you" lists what waits on the owner and never says all clear when a check failed. Totals, Markets, Payout plan and Connections check are tabs.
- Menu: Trade, Money, Setup, Review. Side rail from 1024 px; strip and phone dock below. All links stay visible.
- Effects: glowing cores, gems, light beam, sparkles, card tilt, menu icons. The scene stops when off screen, when the tab is hidden, or when the PC is too slow. Motion OFF, reduced motion and no WebGL keep the cards without 3D.
- Trading logic, safety controls and the API are unchanged. Licences: frontend/THIRD_PARTY_LICENSES.md.

## D261 (user 2026-12-29 "Fix so update button works and make the issue stop happening"): a leftover helper no longer blocks an update
The D260 install rolled back: a TradingAgents run started by the app outlived it with its working folder inside _internal, so Windows refused the move
20 times. Now TradingAgents, Trading-R1, OpenBB and browsers start outside the app folder (a test checks every launch), and the updater closes
programs left running from the app folder after the app exits and before the move. Trading is unchanged. The updater script comes from the OLD app, so
its part first helps on the update AFTER this one.

## D262 (user 2026-12-29 "add the New York hours to the card that so I know"): New York hours on the Order Flow card
The card showed only the London hours, so it looked like London only. It now also shows "New York session: MNQ + MGC 09:30–15:30 ET", read from the same
settings the entry gate uses (09:30–11:00 while "Creamer's hours only" is on). Display only: trading is unchanged.

## D263 (user 2026-12-29 "I wanted it combined with the London button"): New York hours inside the London button
One button now shows both sessions. Tapping it still switches London only, and it says so. Display only: trading is unchanged.

## D264 (user 2026-12-29 "yes add a later button"): "Later" on the update lock screen
The lock screen kept the owner out during trading hours when GitHub could not be reached. "Later" opens the app on the old version until the tab
closes or a newer version comes out; the banner still offers the update. The members' app (client channel) keeps the forced update. Trading is unchanged.

## D265 (user 2026-12-29 "raise the stop limit so his 69 point trades fit"): MNQ stop limit 60 to 70 points, 100K plans
`order_flow_cfg.max_risk_ticks` 240 to 280 in lucid_pro_100k and lucid_flex_100k. Gold, other plan sizes, dollar caps and all other checks unchanged: a 69 point
stop trades 1 micro (about -$140). Check on 21 stored New York sessions (Oct 19 - Nov 16, ESTIMATED delta, short warm-up): 13 trades, none with a
stop between 60 and 70 points, so the result is the same and proves nothing either way. An older study let ALL wide stops through and lost, so the limit
is raised, not removed. UNVERIFIED.
In theory only, NOT built: a $203 standard cap (2 micros at a 50 point stop). Session profit modelled as normal, spread fitted to the published Fast odds
(gives 32 % at half the edge, published 31 %): median pass about 89-94 sessions against 103 at $175. Scripts: docs/results/ar_model_v2/stop_70.

## D266 (user 2026-12-29 "yes add the medium switch"): Medium size for Order Flow, 100K evaluations
`order_flow_cfg.medium` $250 standard / $350 A+, at most 8 micros, switch `medium_on` on the Order Flow card, default OFF, asks before turning on. EVAL
accounts only, 100K plans only. Turning Medium or Fast on switches the other off; if both are ever saved ON, the smaller (Medium) counts. The loss
steps, day limits and every account check still apply. In theory (39-session replay, ESTIMATED delta; model in docs/results/ar_model_v2/stop_70): median pass
about 14 weeks if the edge is real, 25 weeks at half of it, and it fails about 84 % of the time with no edge. UNVERIFIED.

## D267 (user 2026-12-30 "only 1 trade can be executed before creamer strategy times"): one London trade a day
`order_flow_cfg.london.max_trades: 1` in every plan: before 09:30 ET at most one Order Flow trade is placed a day (all markets together), then OF_LONDON_CAP.
Only a placed trade counts, or a signal of the last 5 minutes that may still be placed. New York hours, the shared cap of 4 and the two-losses-in-a-row stop
are unchanged, and the London trade still counts in both. Tighten-only. NOT measured: the trade list of the 39-session replay is not stored, so its effect
on profit is unknown. UNVERIFIED.

## D268 (user 2026-12-30 "if we win 3 in a row to stop for the day"): three wins in a row end the Order Flow day
`order_flow_cfg.stop_after_wins: 3` in every plan, per account, whole session (London + New York); reason CONSECUTIVE_WINS. A trade closed at zero or better
counts as a win, as in the existing win streak. With the cap of 4 a day it can only remove the 4th trade after 3 straight wins. Two losses in a row still stop.
Other strategies unchanged. NOT measured (no stored trade list). The user also decided: no minimum stop, the chart sets it. UNVERIFIED.

## D269 (user 2026-12-31 "Only order flow strategy should be trading"): add-ons of MAIN never open a trade beside Order Flow
With Order Flow ON and NOISE / CANDACE OFF, the late-day leg, the MGC add-on pair and the afternoon fade may only close, never open: no signal, and the order
path refuses too (ORDER_FLOW_ONLY). Before this the late-day option had its own switch and still made a 15:00 signal; with the plan's fast pass also ON it
could have traded on an evaluation. The combined option MAIN + ORDER FLOW (D175) is unchanged. Tighten-only.
