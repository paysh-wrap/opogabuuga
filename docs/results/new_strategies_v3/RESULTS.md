# New strategies v3: can an extra rule-based leg make Lucid Pro evals pass faster? (research only, 2026-12-04)

ALL NUMBERS UNVERIFIED (Yahoo continuous unrolled NQ=F / GC=F, 60m bars, 2024-07-14 to 2026-10-30, about 27 months). No app code, config or commit touched.

## Plain-English answer

**Nothing wins.** Five published, codable rule sets were tested on NQ and GC (10 market/rule pairs, 66 pre-set variants). Five pairs had a variant that cleared "PF above 1 and 40 or more trades" on the oldest half. After freezing it, none showed a statistically real edge on the newest half (every t-stat is below 1; 95% CIs for $/trade straddle zero).

When each frozen leg was added as a 1-micro side leg to the built 150K and 100K eval sims, **pass rate and P(pass within 60 days) did not both hold or rise in any case.** The win-rate criteria are met by some legs, but pass rate fails.

- Per-trade win rate is not the problem. The VB-NQ leg wins 52.7% on the judge half (above NOISE 43.4%), and the combined per-trade win rate does not fall (+2 to +9 pts). It wins often because its stop is a whole prior-day range away: average win about $305, average loss about $301, median risk $637 per micro. That is a coin flip with a very large risk per micro, not an edge.
- **The leg displaces the main engine.** One position per account means that a 1-micro leg taken at 09:00-10:00 and held to 16:00 blocks the 4-5 micro NOISE and CANDACE signals later that day. VB legs trade about 85% of days and block 26 to 156 main trades in the judge half. Result: 150K pass and P60 fall, or pass rises only because trading is slower and fewer accounts bust (P60 falls).
- The two cleanest-looking ideas by pick-window PF (IBS and NR7/inside day on NQ) have only 39 and 20 judge trades. They are too small to judge.
- No candidate improves per-trade win rate on its own beyond NOISE at a significant level, and none raises pass rate. No change to the app is supported.

## Method (frozen before judging)

- Data: Yahoo keyless 60m bars (730 d), tz America/New_York. Session = bars starting 09:00-15:00 ET (NQ) or 08:00-15:00 (GC); flat at 16:00. Entries only on bars starting at or before 14:00 (inside the repo MNQ/MGC windows). Day open = open of the first session bar (09:00 for NQ, not the 09:30 RTH open).
- Costs per the rule yamls: MNQ fee $1.00 RT + 1 tick per side (stop/market), MGC fee $1.60 RT + 1 tick per side; limit TP no slippage. Same bar stop and target: stop first; in the entry bar the stop is live and the target starts next bar.
- Windows: 25-session warm-up, then pick = oldest half (to 2025-09-29 NQ / 2025-09-24 GC, 13 months), judge = newest half (13 months).
- Freeze rule: per (rule, market) take the variant with the highest pick PF among those with pick n >= 40 and PF > 1. Judge numbers of the frozen variant are the only ones that count. Variants are listed below, so the multiple-comparison count is visible: 66 variants x 2 windows.
- Sim: reproduced the built rows exactly first (150K 76.4% pass / median 82 d / P60 25.9; 100K 71.4% / 87 d / P60 14.9) using `pass_faster_v2/sim150_local.py` plus the `final_local.py` patches. The leg is added as event kind KS (1 micro, fixed; per-micro risk and cost in the existing fixed-micro branch; DLL, MLL room, kill distance, consistency day stop all apply). One position: a leg signal is skipped if any NOISE/CANDACE position is open, and while the leg is open main signals are skipped, so no opposite or same-side overlap is possible (hedge lock holds trivially).
- Leg timing for stop-order entries is unknown inside the hour. "end" = the leg is placed at the end of its trigger bar (main has priority inside that bar). "start" = at the start of the bar (leg first). Both are reported; neither passes.
- Sim windows: leg data exist only 2024-07-16 to 2026-10-30, so the sim comparison uses rolling starts from 2024-07-16 (572 starts), split at 2025-09-29. Pass % = share of starts with 60+ sessions of data ahead that passed in the data; P60 = passed within 60 sessions. These are overlapping starts (about one independent path per quarter), so treat as indicative. Bug found and fixed on the way: the sim starts `free = -1`, so events before 09:30 had to be clamped to 0 (first run silently skipped them).
- Correlation: daily sum of R (net $ / risk $) of NOISE+CANDACE as taken by the one-position replay vs the leg, over all 572 days (zero if no trade).

## Candidate table (5 candidates, frozen variant, judge half unless stated)

Targets: win rate >= 43.4, combined win rate not lower, pass not lower, P60 higher. "Leg WR" and PF are per trade, net of cost. n = judge trades.

| # | Candidate (source) | Rules coded | Public claim (not verified by us) | Market: frozen variant | Judge n, trades/mo | Judge WR / PF / $ per trade | Pick WR / PF | Corr daily R with NOISE+CANDACE | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Larry Williams volatility breakout ([WHSelfInvest](https://www.whselfinvest.de/en/trading_strategies_56_volatility_break_out_larry_williams_free.php), also [multi-market test](https://roguequant.substack.com/p/i-backtested-larry-williams-trading)) | Buy/sell stop at open +/- k x prior-session range; stop sm x k x range; target tm x or none; flat 16:00; 1 trade/day | Broker page: "profits variable but none negative" (no numbers); gold TV script PF 1.59-1.72, win 32-34% (author's own) | NQ: k 0.5, stop 2x distance (= one prior range), no target | 203, 15.6 | 52.7 / 1.13 / +$18 (t 0.60, CI -40..+75) | 54.7 / 1.32 | 0.27 (0.34 on days both trade) | Fails pass. Only the wide-stop variants work; the 1x stop variants (WHSelfInvest default) have PF 0.07-0.38 |
| 1b | same | same | same | GC: k 0.25, stop 2x distance, no target | 245, 18.6 | 44.1 / 1.08 / +$11 (t 0.44) | 49.0 / 1.18 | 0.09 | Fails pass; loses on longs, wins only on shorts (-$1,657 long, +$4,254 short) |
| 2 | Williams Smash Day reversal, intraday-flat adaptation ([Rogue Quant](https://roguequant.substack.com/p/i-backtested-larry-williams-trading)) | Day closes beyond prior extreme and makes a new L-day extreme; next day stop entry at smash-day extreme; stop smash-day far side or mid; target 2R or none; flat 16:00 | S&P long side: win 80%, PF 6.94 (2014-24, one author; no stop, holds multi-day, so ours is a different trade) | NQ: no variant passes pick. GC: L 3, stop smash low, 2R | 45, 3.4 | 48.9 / 0.94 / -$13 (t -0.13) | 58.7 / 1.14 | 0.02 | Reject (judge PF below 1; claim not reproduced) |
| 3 | Crabel NR7 / inside-day breakout ([Oxford Strategies](https://oxfordstrat.com/trading-strategies/narrow-range/), [QS](https://quantifiedstrategies.substack.com/p/we-improved-the-nr7-trading-strategy)) | NR7 or inside prior day; stop entry at prior high/low; stop opposite side or mid; target 2R or none; flat 16:00 | Multi-day, 42-market portfolio test, numbers not retrievable | NQ and GC: none passes pick (n < 40 or PF < 1). NQ inside-day/opp-stop looks good (pick 35 trades PF 1.8, judge 20 trades PF 1.8-2.0, win 60%) but is below the 40-trade bar | 20 (NQ ID) | untestable at this n | | | Not enough trades: 1.5/month. Re-test with 5+ years of 1m data |
| 4 | Raschke Turtle Soup, 20-day ([Street Smarts via Oxford Strategies](https://oxfordstrat.com/?p=5614)) | New 20-day extreme (prior one >= 4 sessions old), then recovery through prior level + 5/10 ticks; stop = failed-break extreme; target 1.5R/2R/none; flat 16:00 | No numbers found in any source | NQ: 14 pick / 17 judge trades (PF 1.7-2.3, win 41-47%); GC: 6 trades | 17 (NQ) | n too small | | | Not enough trades: 1.3/month on NQ. Untestable here |
| 5 | IBS mean reversion, intraday-flat adaptation ([QuantifiedStrategies](https://www.quantifiedstrategies.com/?p=1193213), [Alpha Algo](https://algotr.substack.com/p/the-mean-reversion-portfolio-that)) | Prior-session IBS = (C-L)/(H-L) < 0.20 or 0.25 -> long at the open, flat 16:00; protective stop sm x prior range (published rule has none and holds overnight) | IBS profitable on ES, NQ, YM (paywalled, no numbers); 30-yr stock-index edge, noted weak around 2018 | NQ: th 0.20 long only, stop 0.5x range | 39, 3.0 | 43.6 / 1.11 / +$19 (t 0.26) | 54.8 / 1.81 | 0.03 | Win rate marginally above 43.4 on 39 trades; PF fell from 1.81 to 1.11; pass fails |
| 5b | same | same | same | GC: th 0.25 long only, stop 0.5x | 60, 4.6 | 41.7 / 1.33 / +$50 (t 0.84) | 45.0 / 1.25 | 0.04 | Win rate below 43.4: fails the rule |

Supplement (IBS, frozen thresholds, Yahoo DAILY Globex-day open to close, not the same clock): NQ PF 0.88 (2000-12, 646 trades), 1.36 (2013-21, 331), 1.01 (2021-10 to 2024-07, 159), 1.45 (2024-07 on, 95); GC PF 1.10, 1.16, 0.91, 1.20. The effect is regime dependent: flat in 2021-24 on NQ.

All 8 variants per pair, with pick and judge numbers, are in `data/screen_out.json`. Plateau view for the one winner-by-WR (VB-NQ, judge PF): 0.08, 0.12, 1.09, 1.24 (k .25) and 0.20, 0.22, 1.23, 1.13 (k .5). Only the "stop = one prior range" cells are positive; they are all low-PF, high-risk-per-micro, and its quarterly PF swings from 0.63 to 3.24.

## Does it speed up the built evals? (paired, same starts, 1-micro leg of the frozen variant)

Built row alone, starts from 2024-07-16: 150K pass 53.8% / P60 19.1% (judge half 39.9 / 22.1); 100K 64.5 / 11.7 (judge half 77.0 / 14.6). (Short-window numbers; the long-run built rows are 76.4/25.9 and 71.4/14.9.) Cells = pass% / P60% with the leg; "end" timing first, "start" in brackets. Pass must not drop AND P60 must rise.

| Leg | 150K judge half | 150K all starts | 100K judge half | 100K all starts | Pass rate holds and P60 rises? |
|---|---|---|---|---|---|
| VB-NQ | 24.4 / 11.3 (77.9 / 9.4) | 26.9 / 14.0 (54.4 / 4.1) | 38.0 / 7.0 (54.0 / 11.7) | 32.9 / 7.6 (47.0 / 6.4) | No (P60 down in all 8 cells; pass down in 7) |
| VB-GC | 20.2 / 11.3 (32.4 / 0.5) | 13.1 / 5.3 (67.6 / 0.8) | 16.9 / 8.0 (29.6 / 14.6) | 29.4 / 3.3 (45.0 / 6.0) | No |
| IBS-NQ | 33.8 / 23.5 (46.9 / 16.0) | 30.6 / 21.1 (30.6 / 11.7) | 59.2 / 11.3 (68.5 / 7.5) | 41.1 / 12.1 (49.1 / 6.2) | No (the one P60 gain, 150K judge half "end", comes with pass -6 pts and -23 pts on all starts) |
| IBS-GC (fails WR rule) | 32.4 / 15.5 | 46.4 / 16.2 | 62.4 / 15.0 | 47.4 / 11.7 | No |
| SMASH-GC (fails PF) | 46.5 / 1.9 (20.7 / 1.9) | 53.4 / 12.7 (35.3 / 12.7) | 87.3 / 11.7 (89.2 / 11.7) | 61.4 / 14.2 (64.7 / 14.2) | No |

Combined per-trade win rate (NOISE+CANDACE with the leg vs without, one-position replay, judge half; base 39.9%): VB-NQ 42.3 ("end") / 49.1 ("start"); IBS-NQ 40.2 / 40.6; VB-GC 42.9 / 45.1. So criterion 2 holds; the pass criteria (3 and 4) are what fail. The "start" cells with a higher pass % come with lower P60: more accounts survive, slower. Flip counts (starts that passed only without the leg versus only with it) are in `data/sim_out.json`; losses exceed gains in 17 of 20 cells.

## Why this keeps failing (read with the earlier v2 and sprint findings)

1. A same-account side leg is capped by the one-position rule. Any leg that trades most days sits in the way of NOISE/CANDACE, which are sized 4-5 micros on 150K. Replacing a 5-micro trade with a 1-micro trade cannot speed a $9,000 target.
2. The legs have no measurable edge (all |t| below 1, 27 months). PF of 1.1 on 200 trades is inside the noise.
3. Wide stops buy high win rate at the price of risk per micro ($330-$640 median). That fits poorly with $600 DLL (25K), a $1,000 EOD MLL (25K) and the 38% consistency stop.
4. Gold results are dominated by one direction and one regime (the 2024-26 gold bull market); VB-GC shorts earn, longs lose.

## What was not tested (and why)

- Intraday ORB variants (QuantConnect first-candle ORB: pre-registered, [failed out of sample 2015-19](https://www.quantconnect.com/forum/discussion/21814/opening-range-breakout-on-nasdaq-100-futures-pre-registered-replicated-with-real-orders-failed-out-of-sample/); Crabel 30-minute ORB): ORB family already tested in `session9/reports/orb.md` and `asia_london`; needs 5m/1m data we do not have for more than 60 days. TradeLink MNQ ORB retest and vendor claims (PF 1.38-1.48, win 49-76%): closed or unverifiable and the same family.
- Four literature suggestions from another session in this run (same-hour continuation, last-session momentum on NQ/GC, GC short day-session bias, pre-FOMC drift): outside the 5-candidate limit and not run. The last-session one overlaps the repo's D166 late-day leg (rejected). FOMC dates are not in the repo. They remain open ideas for a later round.
- last30days (engine v4.9, Reddit and web sources blocked on this network, Hacker News only): no usable evidence for this topic. All candidate discovery came from web search; no YouTube was used.

## Reproduce

`python3 docs/results/pass_faster_v2/prep.py <scratch>` (writes the fake days.pkl that `sim150_local.py` reads; set its PKL path) then in `scripts/`: `getdata.py` (Yahoo, keyless), `screen.py` (pick/freeze/judge, writes `data/screen_out.json` and `data/trades_*.csv`), `run_sim.py` (built-row repro + leg sims, `data/sim_out.json`), `stats.py` (correlation, win rates, t-stats, `data/stats_out.json`), `ibs_daily.py` (supplement). Engine: `engine.py`; sim glue: `legsim.py`. Note: the first sim run showed 150K judge-half pass 77.9% with VB-NQ "start"; it comes with P60 9.4% (slower, fewer busts) and is not a win.
