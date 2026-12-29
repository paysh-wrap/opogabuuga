# Pass faster with trade FILTERS (research only, 2026-12-04)

UNVERIFIED research. No app code, config or commit touched. Scripts here: `get_data.py` (daily Yahoo bars), `filterlib.py` (features, 198 filter configs, sim patch), `repro.py`, `stage1.py` (rank on PICK), `stage3.py` (frozen judge test + bootstrap + Holm), `report.py`. Run from `backend/` with `PYTHONPATH=<this dir>:.`. Logs: `config_log.csv` and `stage1_log.json` (every config tried), `stage3_results.json`.

## Plain-English answer

- **Nothing wins.** None of the 4 frozen filters passes all the gates (win rate not lower, P(<=60d) and P(<=45d) better, pass rate not worse, Holm). The built rows stay as they are.
- **The new win-rate rule removes most ideas.** I tried 198 filter configs. Only 81 kept the NOISE, CANDACE and combined win rate at or above the unfiltered one on 2021-10..2023-12 (117 lowered it and were dropped, 11 skipped no trade at all). Only 70 of those 81 skip at least one trade, and only 4 families also gained speed in the eval sim on both 150K and 100K with pass not lower (on PICK). Those 4 were frozen (the ranking found fewer than 5).
- **Two of the 4 fail the win-rate rule on the judge window (2024-26):** "VIX > 30 skip NOISE" (NOISE 43.3 -> 43.1) and "prior-day range > 2 ATR skip NOISE" (43.3 -> 42.7). Their PICK win-rate gain did not hold, so they are disqualified.
- **Two keep or raise the win rate in both windows but do not speed up passing:**
  - "VIX < 16 skip CANDACE" is the near miss. CANDACE win rate 41.6 -> 46.5 (pick), 37.3 -> 37.5 (judge). On 150K P(<=60d) +2.6 [+0.5, +6.8] and P(<=45d) +0.6 on the judge window. But pass rate is -1.2 [-5.4, +3.4], below the -2 floor on the CI, and Holm p is 0.053. On 100K pass is -5.1 [-9.8, 0.0]. It skips 41% of judge-window CANDACE trades, so profit per day falls, even though each trade is better (expectancy $5.4 -> $7.1 per micro).
  - "CANDACE against the overnight gap (> 0.1 ATR)" lifts CANDACE win rate (41.6 -> 44.7 pick, 37.3 -> 41.0 judge) but costs speed and pass (150K pass -19.5).
- **Why filters struggle here:** the two strategies together fire only about 0.8 trades per trading day. A filter that drops 10-40% of trades removes the volume that reaches the target; per-trade gains of a few dollars do not make up for it. A single skipped winner can also flip a whole 60-day path, so paired start-by-start differences swing by 10 points or more (see prange/gap rows).
- **Honest caveat on size of the evidence:** the judge window is still a sub-sample of what earlier studies used (SYNTHESIS says 2024-26 is burned for old families). Filters were ranked on PICK only. With 4 frozen candidates and 2 plans, Holm is across 8 tests.
- **Recommendation:** build no filter. The one worth re-testing on fresh data (2026-11 on or a paper run) is "VIX < 16 skip CANDACE", only as a quality filter (higher win rate per trade), not as a speed lever.

## Top table (frozen filters; judge window = starts 2024-01..2026-10 with >= 60 d of data left; paired block bootstrap, block 120, 5,000 resamples; WR = per-trade win rate)

All differences are filtered minus built, in percentage points. "WR gate" = NOISE, CANDACE and combined win rate not lower in BOTH windows. Verdict = all gates: WR gate; P(<=60) CI lower > 0 and P(<=45) and P(<=60) point > 0; pass point >= 0 and CI lower >= -2; Holm-adjusted p < 0.05 (8 tests).

| filter (frozen on PICK) | plan | WR NOISE pick | WR NOISE judge | WR CANDACE pick | WR CANDACE judge | WR combined pick / judge | dP(<=60) judge [CI] | dP(<=45) judge | dPass judge [CI] | Holm p | WR gate | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| vix>30|N | 150K | 43.4 -> 46.0 | 43.3 -> 43.1 | 41.6 -> 41.6 | 37.3 -> 37.3 | 42.8 -> 44.5 / 41.7 -> 41.5 | +0.5 [+0.0, +1.2] | +0.6 | +3.6 [+0.5, +9.8] | 0.235 | FAIL | no: win rate lower, speed gate, Holm |
| vix>30|N | 100K | 43.4 -> 46.0 | 43.3 -> 43.1 | 41.6 -> 41.6 | 37.3 -> 37.3 | 42.8 -> 44.5 / 41.7 -> 41.5 | +2.5 [+0.3, +5.7] | +0.8 | +0.8 [+0.0, +2.3] | 0.099 | FAIL | no: win rate lower, Holm |
| vix<16|C | 150K | 43.4 -> 43.4 | 43.3 -> 43.3 | 41.6 -> 46.5 | 37.3 -> 37.5 | 42.8 -> 44.3 / 41.7 -> 42.3 | +2.6 [+0.5, +6.8] | +0.6 | -1.2 [-5.4, +3.4] | 0.053 | ok | no: pass gate, Holm |
| vix<16|C | 100K | 43.4 -> 43.4 | 43.3 -> 43.3 | 41.6 -> 46.5 | 37.3 -> 37.5 | 42.8 -> 44.3 / 41.7 -> 42.3 | +3.9 [+0.0, +11.6] | +1.4 | -5.1 [-9.8, +0.0] | 0.274 | ok | no: speed gate, pass gate, Holm |
| prange/ATR>2.0|N | 150K | 43.4 -> 44.8 | 43.3 -> 42.7 | 41.6 -> 41.6 | 37.3 -> 37.3 | 42.8 -> 43.7 / 41.7 -> 41.2 | +0.0 [-1.4, +1.1] | -0.6 | -12.6 [-35.8, +1.6] | 1.000 | FAIL | no: win rate lower, speed gate, pass gate, Holm |
| prange/ATR>2.0|N | 100K | 43.4 -> 44.8 | 43.3 -> 42.7 | 41.6 -> 41.6 | 37.3 -> 37.3 | 42.8 -> 43.7 / 41.7 -> 41.2 | -0.2 [-1.6, +1.6] | +0.0 | -11.0 [-34.6, +0.6] | 1.000 | FAIL | no: win rate lower, speed gate, pass gate, Holm |
| against gap(>0.1)|C | 150K | 43.4 -> 43.4 | 43.3 -> 43.3 | 41.6 -> 44.7 | 37.3 -> 41.0 | 42.8 -> 43.7 / 41.7 -> 42.9 | -0.8 [-6.2, +3.9] | -1.4 | -19.5 [-40.0, -6.4] | 1.000 | ok | no: speed gate, pass gate, Holm |
| against gap(>0.1)|C | 100K | 43.4 -> 43.4 | 43.3 -> 43.3 | 41.6 -> 44.7 | 37.3 -> 41.0 | 42.8 -> 43.7 / 41.7 -> 42.9 | +0.2 [-3.9, +4.5] | -0.9 | -13.6 [-35.7, -0.9] | 1.000 | ok | no: speed gate, pass gate, Holm |

Win-rate columns are before -> after (percent of trades that closed with positive P&L; NOISE 740 trades, CANDACE 304 trades after the sim's risk cap). Where a filter does not touch a strategy its win rate is unchanged by construction.

## Built-row reproduction (exact, before anything else)

Same sim as pass_faster_v2 (`final_local.py`), rolling start every trading day, all rules as built (EOD MLL, DLL, 40% consistency + 38% day stop, one position, no hedge). Result: 150K pass 76.4%, median 82 d; 100K pass 71.4%, median 87 d. Matches documented rows exactly (`repro.py`, `stage3.py` print the same numbers).

## Method

- **Data:** per-trade streams exactly as the sim loads them (NOISE $100-stop stream 740 trades, CANDACE 304 trades). Daily Yahoo bars (yfinance, no login): QQQ (RTH open/close for gap and trend; NQ=F's daily bar opens at 18:00 ET, so its gap would be meaningless), ^VIX, ^VXN, NQ=F and GC=F downloaded (GC=F not used: MGC is not in these streams).
- **No lookahead:** VIX/VXN, ATR, range, MA trend and prior-day P&L use the prior close; the gap uses the QQQ open, known at 09:30, and every entry is at 09:35 or later; same-day cross-strategy features use only trades that had already exited before the entry bar.
- **Config families tried (198 total, each for NOISE-only, CANDACE-only, both):** VIX level high/low, VIX 1-day change, VXN level, prior-day range/ATR, gap size, gap direction vs side, side vs SMA20/SMA50/5-day trend, day of week, entry minute early/late, other strategy's earlier closed outcome that day, prior-day P&L (own, combined), FOMC decision days. Full list with PICK numbers: `config_log.csv`.
- **FOMC:** dates typed from memory of the public Fed calendar (UNVERIFIED). CPI and NFP dates were NOT built (no public schedule file offline), so they are skipped.
- **Ranking (PICK only, starts 2021-10..2023-12):** 1) win-rate gate (N, C, combined not lower), 2) eval sim on built 150K and 100K, 3) keep configs with P(<=60d) up on both plans and pass not lower on both, 4) best per family by mean P(<=60d) gain. Result: 4 frozen. The judge window was not looked at before freezing.
- **Judge test:** the same sim with the filtered streams (filter applied to the whole stream, as a live rule would be), paired block bootstrap on start days, win-rate CI by paired day-block bootstrap.
- **Limits:** signal-day features are computed from the unfiltered stream (prior-day P&L, cross-strategy), a small approximation. Day-of-week filters were already tried by pass_faster_v2/final_search and did not help; they are included here only for the win-rate rule.

## Win rate and expectancy per filter (before -> after, paired CI)

| filter | strategy | window | trades before -> after | WR before -> after | dWR [paired 95% CI] | expectancy $/micro before -> after |
|---|---|---|---|---|---|---|
| vix>30|N | N | PICK | 327 -> 300 | 43.4 -> 46.0 | +2.57 [-0.20, +4.99] | 22.6 -> 30.4 |
| vix>30|N | C | PICK | 154 -> 154 | 41.6 -> 41.6 | +0.00 [+0.00, +0.00] | 6.6 -> 6.6 |
| vix>30|N | ALL | PICK | 481 -> 454 | 42.8 -> 44.5 | +1.67 [-0.06, +3.88] | 17.5 -> 22.3 |
| vix>30|N | N | JUDGE | 413 -> 406 | 43.3 -> 43.1 | -0.24 [-0.64, -0.09] | 24.8 -> 25.7 |
| vix>30|N | C | JUDGE | 150 -> 150 | 37.3 -> 37.3 | +0.00 [+0.00, +0.00] | 5.4 -> 5.4 |
| vix>30|N | ALL | JUDGE | 563 -> 556 | 41.7 -> 41.5 | -0.19 [-0.48, -0.06] | 19.6 -> 20.3 |
| vix<16|C | N | PICK | 327 -> 327 | 43.4 -> 43.4 | +0.00 [+0.00, +0.00] | 22.6 -> 22.6 |
| vix<16|C | C | PICK | 154 -> 127 | 41.6 -> 46.5 | +4.90 [+1.98, +5.08] | 6.6 -> 11.5 |
| vix<16|C | ALL | PICK | 481 -> 454 | 42.8 -> 44.3 | +1.45 [+0.00, +2.82] | 17.5 -> 19.5 |
| vix<16|C | N | JUDGE | 413 -> 413 | 43.3 -> 43.3 | +0.00 [+0.00, +0.00] | 24.8 -> 24.8 |
| vix<16|C | C | JUDGE | 150 -> 88 | 37.3 -> 37.5 | +0.17 [-0.55, +4.68] | 5.4 -> 7.1 |
| vix<16|C | ALL | JUDGE | 563 -> 501 | 41.7 -> 42.3 | +0.57 [+0.23, +2.34] | 19.6 -> 21.7 |
| prange/ATR>2.0|N | N | PICK | 327 -> 315 | 43.4 -> 44.8 | +1.34 [+0.51, +1.70] | 22.6 -> 26.2 |
| prange/ATR>2.0|N | C | PICK | 154 -> 154 | 41.6 -> 41.6 | +0.00 [+0.00, +0.00] | 6.6 -> 6.6 |
| prange/ATR>2.0|N | ALL | PICK | 481 -> 469 | 42.8 -> 43.7 | +0.88 [+0.27, +1.13] | 17.5 -> 19.8 |
| prange/ATR>2.0|N | N | JUDGE | 413 -> 398 | 43.3 -> 42.7 | -0.63 [-1.40, -0.13] | 24.8 -> 24.9 |
| prange/ATR>2.0|N | C | JUDGE | 150 -> 150 | 37.3 -> 37.3 | +0.00 [+0.00, +0.00] | 5.4 -> 5.4 |
| prange/ATR>2.0|N | ALL | JUDGE | 563 -> 548 | 41.7 -> 41.2 | -0.50 [-0.90, -0.28] | 19.6 -> 19.6 |
| against gap(>0.1)|C | N | PICK | 327 -> 327 | 43.4 -> 43.4 | +0.00 [+0.00, +0.00] | 22.6 -> 22.6 |
| against gap(>0.1)|C | C | PICK | 154 -> 103 | 41.6 -> 44.7 | +3.10 [+2.49, +6.14] | 6.6 -> 10.6 |
| against gap(>0.1)|C | ALL | PICK | 481 -> 430 | 42.8 -> 43.7 | +0.89 [-0.16, +2.03] | 17.5 -> 19.7 |
| against gap(>0.1)|C | N | JUDGE | 413 -> 413 | 43.3 -> 43.3 | +0.00 [+0.00, +0.00] | 24.8 -> 24.8 |
| against gap(>0.1)|C | C | JUDGE | 150 -> 83 | 37.3 -> 41.0 | +3.63 [+1.87, +4.51] | 5.4 -> 6.3 |
| against gap(>0.1)|C | ALL | JUDGE | 563 -> 496 | 41.7 -> 42.9 | +1.20 [-0.11, +1.93] | 19.6 -> 21.7 |

## Eval sim detail, all plans (judge window; 50K and 25K are proxy streams ($100-stop NOISE) and directional only)

| filter | plan | base P60 / P45 / pass (judge) | dP60 [CI] | dP45 [CI] | dPass [CI] | dP60 pick | dP45 pick |
|---|---|---|---|---|---|---|---|
| vix>30|N | 150K | 22.6 / 12.4 / 63.4 | +0.5 [+0.0, +1.2] | +0.6 [+0.0, +1.7] | +3.6 [+0.5, +9.8] | +4.9 | +5.3 |
| vix>30|N | 100K | 15.0 / 3.9 / 71.9 | +2.5 [+0.3, +5.7] | +0.8 [+0.0, +2.3] | +0.8 [+0.0, +2.3] | +1.4 | +3.5 |
| vix>30|N | 50K proxy | 27.1 / 16.0 / 51.0 | +1.1 [+0.0, +3.1] | +0.8 [+0.0, +2.2] | +0.9 [+0.0, +2.8] | +6.0 | +5.1 |
| vix>30|N | 25K proxy | 34.4 / 23.7 / 54.1 | +0.3 [+0.0, +0.9] | +0.5 [+0.0, +1.4] | +0.0 [+0.0, +0.0] | +3.7 | +3.7 |
| vix<16|C | 150K | 22.6 / 12.4 / 63.4 | +2.6 [+0.5, +6.8] | +0.6 [+0.0, +1.9] | -1.2 [-5.4, +3.4] | +0.8 | +1.2 |
| vix<16|C | 100K | 15.0 / 3.9 / 71.9 | +3.9 [+0.0, +11.6] | +1.4 [+0.0, +4.3] | -5.1 [-9.8, +0.0] | +2.3 | +0.0 |
| vix<16|C | 50K proxy | 27.1 / 16.0 / 51.0 | +2.8 [+0.0, +8.2] | +3.6 [+0.0, +9.9] | +1.2 [-4.0, +13.5] | +4.1 | +2.5 |
| vix<16|C | 25K proxy | 34.4 / 23.7 / 54.1 | -0.5 [-2.8, +4.0] | +1.7 [-1.1, +7.9] | -0.6 [-3.7, +4.7] | +2.5 | +2.9 |
| prange/ATR>2.0|N | 150K | 22.6 / 12.4 / 63.4 | +0.0 [-1.4, +1.1] | -0.6 [-1.6, +0.0] | -12.6 [-35.8, +1.6] | +1.4 | +1.8 |
| prange/ATR>2.0|N | 100K | 15.0 / 3.9 / 71.9 | -0.2 [-1.6, +1.6] | +0.0 [+0.0, +0.0] | -11.0 [-34.6, +0.6] | +0.6 | +0.2 |
| prange/ATR>2.0|N | 50K proxy | 27.1 / 16.0 / 51.0 | +0.2 [-1.9, +1.4] | +0.3 [+0.0, +0.9] | +2.2 [+0.0, +4.3] | +1.2 | +2.1 |
| prange/ATR>2.0|N | 25K proxy | 34.4 / 23.7 / 54.1 | -1.9 [-3.6, +0.6] | -0.3 [-2.8, +4.3] | +0.3 [-0.5, +0.9] | +0.4 | +2.1 |
| against gap(>0.1)|C | 150K | 22.6 / 12.4 / 63.4 | -0.8 [-6.2, +3.9] | -1.4 [-5.4, +1.4] | -19.5 [-40.0, -6.4] | +1.0 | -1.6 |
| against gap(>0.1)|C | 100K | 15.0 / 3.9 / 71.9 | +0.2 [-3.9, +4.5] | -0.9 [-2.8, +0.3] | -13.6 [-35.7, -0.9] | +0.4 | +0.8 |
| against gap(>0.1)|C | 50K proxy | 27.1 / 16.0 / 51.0 | +0.0 [-3.9, +3.7] | +0.3 [-3.7, +5.0] | +3.9 [-1.2, +15.8] | -1.8 | -0.6 |
| against gap(>0.1)|C | 25K proxy | 34.4 / 23.7 / 54.1 | -1.4 [-5.1, +1.7] | -3.6 [-8.5, +1.2] | -2.3 [-23.7, +8.1] | -1.0 | +1.6 |

Proxy rows: the built 50K/25K rows use a $75-stop NOISE stream that is not in the repo, so these are directional. No proxy row shows a consistent gain either.
