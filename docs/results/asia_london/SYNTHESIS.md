# Synthesis: best prop-firm strategy for Asia/London (MGC) and New York (MNQ) (UNVERIFIED)

Date 2026-12-03. Question: which strategy fits Lucid Pro rules, does not hurt win/pass rate, and could speed passing. No app code changed, nothing committed. This file only weighs the evidence in this folder (RESULTS.md, YOUTUBE_RESULTS.md, PROPFIRM_RESEARCH.md, STATISTICIAN_REVIEW.md, PASS_RATE_IMPACT.md; last30days_*.md skimmed).

## Search and data boundaries
- Backtests: Yahoo keyless GC=F / NQ=F continuous UNROLLED futures (not MGC.v.0, not MGC/MNQ). 1h about 2.4 years (2024-07 to 2026-12); 5m only about 70 sessions (from 2026-09-24). 1 micro, costs MGC $3.60, MNQ $2.00 per round trip. Entries on bar close, stop before target.
- Research: last30days (2 topics, window 2026-11-03 to 2026-12-03), 8 YouTube searches (2 transcripts via search, others 429/junk), 7 web searches, 13 saved transcripts. Evidence is mostly seller/affiliate/payout-screenshot content. last30days gold run: nothing strategy-relevant (Reddit price chatter); the Asia/NY prop run: "nothing solid this window" (Tradeify TV livestreams, no rules).
- Roughly 150 variants logged (about 20 distinct ideas). Multiple-testing applies to every "winner" below.

## Candidate table
PF = profit factor. "OOS" = last 35% of days (from 2026-02-03 on 1h; 2026-11-09 on 5m). Consistency/DLL fit is judged at 1 micro, 40% rule, $475 day stop.

| # | Candidate | Source | Data | Trades | PF held-out | Consistency / DLL fit | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | MGC Asia (18:00 bar) range break, midpoint stop, 2R, flat 01:00 (jHEXI proxy) | YouTube jHEXI0JQtn0 (claims PF 7.29 on 30d, own 365d PF 1.30) | Yahoo 1h 2.4y | 458 | OOS 1.37 (IS 1.08); full 1.23 | Largest-day share not measured; median risk $83, tail $1,113 per micro; adds a 2nd loss source before NY | Best of the lot but NOT distinguishable from zero (t 1.47, PF CI 0.93-1.60); hurts EVAL pass 10-15 pts; Jan-Jun 2026 gold spike carries it |
| 1b | Same, true 30m range on 5m | same | Yahoo 5m 70d | 39 | OOS 1.44 (14 trades) | n/a | Too small to say anything |
| 2 | MGC Asia(18-02) range breakout, opposite-side stop, 1.5-2R | RESULTS.md cand 1 | Yahoo 1h | 93 OOS | 1.09 (IS 1.05) | not tested | Gross edge cents per R; picked from 4 combos; noise |
| 3 | MGC Tokyo 19:00 ORB | RESULTS.md cand 4 | Yahoo 1h | 193 OOS | 1.06 (IS 0.98) | n/a | Sign flips IS to OOS: regime, no edge |
| 4 | MGC/MNQ Asia fade, fade+ATR, EMA variants (cands 2, 6, 7, 8) | coordinator / RESULTS.md | Yahoo 1h | 1-116 | MGC 0.69; MNQ 0.90, 1.08 (11 trades), 0.51, 0.21 | n/a | Negative or untestable (ATR filter leaves ~0 gold days) |
| 5 | London 03:00 ORB (MGC, MNQ) | RESULTS.md cand 3 | Yahoo 1h | 137 / 148 OOS | 0.88 / 0.88 | n/a | Reject |
| 6 | COMEX 08:20 ORB | RESULTS.md cand 5 | Yahoo 5m | ~45 | MGC 0.76-0.90; MNQ 0.33-0.35 | n/a | Reject |
| 7 | MGC London breakout (mql5 777540; claims PF 1.38, 715 trades) | MQL5 seller blog | Yahoo 1h 2.4y | 486 | 1.07 OOS, 1.00 full, IS 0.94 | DD $6.9k at 1 micro breaches a $1k EOD DD | Not reproduced; reject |
| 8 | Asia sweep + BoS (Umar Punjabi) | traderssecondbrain | Third-party sim | 342 | 0.75 | 5 of 35 Topstep starts passed | Documented loser |
| 9 | NY 15m ORB (DQUm5RFZEZY; claims PF 1.15, 1,670 trades) | YouTube | Yahoo 5m 70d | 47 (MNQ), 48 (MGC) | MNQ 1.34 on 15 trades, full 0.92-0.96; MGC 1.17-1.22 | not tested | Neither confirmed nor refuted; MNQ not supported |
| 10 | NY first-candle FVG (Qx; claims 81% win) | YouTube | Yahoo 5m 70d | 21 | MNQ 0.75-0.82 | n/a | Claim not reproduced |
| 11 | NY 1m FVG scalp (mz), deymRD retest | YouTube | 5m proxies | 25-47 | MNQ 0.73-1.07 | n/a | Not fair tests; flat/negative |
| 12 | Zarattini first-candle ORB (negative control) | mql5 776235 | Paper: NQ 2015-26, ~2,934 sessions; ours 5m 70d | 47-48 | Paper net +0.002R (t 0); ours MGC 1.4-2.0, MNQ 10R 0.65 OOS | MNQ: one day = 182-234% of net, fails 40%; MGC 2R largest day 38% | Control only; net zero after costs |
| 13 | MFM (NQ open, ICT sweep), NC8 gold Asia, fw9, THNY, QmPUp | YouTube | none | 0 | n/a | n/a | Discretionary/no stats; overlaps CANDACE; not codable |
| 14 | One-trade/day + daily lock overlay | propfirmapp / NinjaTrader articles | none | 0 | n/a | designed for consistency/DLL | Design idea, untested; app already has D138 day stop |

## What the evidence supports
- Well-established (several independent sources agree): most published Asia/London/NY rule sets lose or are flat once costs and honest data are applied (cands 3-8, 10, 11 all PF < 1 or noise). Headline claims (PF 7.29, PF 1.38, 81% win) did not reproduce. Prop pass rates are low in general (~14% pass; Topstep 16.8% of 2025 Combines; secondary data).
- Single-study, unreplicated: jHEXI Asia MGC (PF about 1.2). It is one rule on one proxy and one data vendor, positive mainly in Jan-Jun 2026 (other 368 trades PF 0.96; minus top 10 trades -$1,418). Permutation p 0.044 for one pre-chosen test; deflated for about 20 ideas about 0.9.
- Contested: none among quality sources; the contest is seller claims versus our tests.
- Pass-rate impact (PASS_RATE_IMPACT.md, one analysis, NY baseline lacks D57 shrink/brake, Asia assumed independent): adding the Asia leg lowers pass on all four plans (25K 46 to 31, 50K 60 to 46, 100K 75 to 63, 150K 79 to 68) and raises bust by the same amount. Median days drop (25K 49 to 28), but that is survivorship. Direction held across plans, two eras and three variants; exact points are not reliable. A 25%-of-DLL stop cap helps only 25K/50K and never restores NY-only.
- Evidence gaps (searched, not found): any mechanically specified strategy designed around trailing/EOD DD + DLL + consistency with audited stats; any MNQ Asia/London edge (PF 0.91-0.99 over 2.4 years); any NY rule tested on more than 70 sessions; MGC.v.0 or 1m data; intrabar fills; roll handling; Lucid-account live results; correlation of Asia and NY days measured with real data.

## Confidence
Low. The weakest links are Yahoo unrolled data, a 1h proxy of the video rule, 2.4 years of one gold regime, and about 150 tries. Nothing here can support adding a strategy; the pass-rate result is the strongest finding and it is negative.

## What would change the verdict (statistician's frozen test)
Run only jHEXI-style Asia MGC, frozen before touching data:
1. Rule: 30m range (18:00-18:30) from 1m/5m, 5m close outside = entry, midpoint stop, 2R only, flat 01:00, Mon-Thu sessions, stop slippage 2 ticks, costs at least $3.60 RT.
2. Data: Databento MGC.v.0 (volume roll; never MGC.c.0) 1m, 2019-2026, about 1,350 trades. Pick any residual choice (TP 2.0 vs 2.2, range) on 2019-2023 only; judge on 2024-2026 with no search on the judge set.
3. Pass criteria, ALL required: OOS block-bootstrap 95% lower bound of mean $/trade > 0 at 2x costs; permutation p < 0.01; deflated against all variants tried; PF > 1.1 with the best quarter removed; positive in at least 5 of 7 calendar years.
4. Then at least 12 months (about 190 trades) forward in SHADOW.
5. Then re-run the pass-rate sim with the real NY stream including D57 shrink and brake, a measured Asia/NY correlation, and consistency overlay. If it still lowers EVAL pass, restrict it to FUNDED only (per PASS_RATE_IMPACT.md recommendation).
Power caveat: even 2019-2026 gives about 70% power for a +$11.5/trade edge; a shrunk edge of about $6 is undetectable.

## Bottom line (plain English)
1. No Asia, London or New York strategy tested here has proven it keeps the win/pass rate and speeds passing.
2. The one survivor, the jHEXI Asia gold range break on MGC (PF about 1.2), is statistically indistinguishable from luck and leans on the early-2026 gold spike.
3. Adding it made EVAL pass rate worse by 10-15 points on every plan, so it does not "speed passing" in any useful sense.
4. London, NY ORB/FVG and all MNQ Asia/London variants were flat or negative or too small to judge; keep NOISE + CANDACE as the NY engine.
5. Next step only if you want it: the frozen Databento MGC.v.0 test above, FUNDED-only if it ever passes; nothing goes in the app now.
