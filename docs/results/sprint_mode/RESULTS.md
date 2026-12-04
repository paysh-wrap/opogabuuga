# SPRINT eval mode: do repeated fast attempts beat the built slow row? (research only, 2026-12-04)

UNVERIFIED research. No app code, config or commit touched. Scripts: `sprint_lib.py` (sim + reset chains + Kaplan-Meier + bootstrap), `run_grid.py` (grid, 1,710 configs -> `grid.json`), `analyze.py` (picks, bootstrap, costs -> `analysis_out.md`, `summary.json`), `timestop.py`, `core_only.py`. Run from `backend/` with `PYTHONPATH=.`.

## Plain-English answer

- **Faster: yes. Cheaper: no.** With an immediate restart after every bust, a sprint size reaches the first passed account in 25-55% fewer trading days than the built row on the judge window (2024-26): 150K 91 vs 161 (-43%), 100K 89 vs 133 (-33%), 50K proxy -55%, 25K proxy -25%. It does so by buying about 3 to 4 attempts instead of about 1.1 to 1.2, so the fees are about 2.5x the built row on 150K and 100K.
- **Nothing is a clean win on the plans that matter.** The win rule needs (a) a paired-bootstrap CI for the days difference that is entirely below zero AND (b) cost within 1.5x built.
  - 150K: days win (-68 d, CI [-105, -20]) but cost 2.63x. No.
  - 100K: days CI touches zero ([-91, +1]) and cost 2.54x. No.
  - 25K (proxy): days CI [-57, -2], cost 2.60x. No.
  - 50K (proxy): formal WIN (-67 d, CI [-113, -27], cost 1.45x) but this is the $100-stop proxy stream and the cost ratio is 1.57x if every restart pays the full price. Directional only; do not treat as a verified win.
  - One more formal pass: 100K "pick D" (built size plus the D166 late leg, 2 micros). It is not a sprint (single-attempt pass 55.7%, no bigger size), it is exploratory pick 4 of 4 (multiple comparisons), the CI upper bound is -1 day, and earlier work already found the late leg costs about 10 pass-points in 2024-26. Not a win.
- **The pass rate you would hope to keep (40-50%) is not what you get out of sample.** Picked on 2021-23 the cost-capped sprint picks pass 47-52% per attempt; on 2024-26 the same configs pass 30-39% (150K 37%, 100K 39%, 50K 30%, 25K 33%) and the most aggressive ones 14-24%. That is why attempts and cost jump on the judge window: the PICK-time cost cap (<=1.5x built) held in 2021-23 (cost ratio about 1.5) but not in 2024-26 (2.5-2.6x).
- **Price of speed on the judge window, 150K:** about 70 days saved for about $630 extra, roughly $9 per trading day saved (100K about $11, 25K about $12, 50K about $2 on the proxy). Whether that is worth it depends on what a trading day is worth to you; fees are UNVERIFIED.
- **Speed is mostly bought with the late-day leg and no brake.** All four cost-capped picks use the D166 late leg (UNVERIFIED, decaying edge) and no brake. Without the late leg (core-only, `core_only_out.md`) the days saved shrink to about 25 days (150K 134 vs 161, 100K 110 vs 133) at 1.9-2.1x cost.
- **Wide intervals.** Expected days to first pass has a 95% CI of roughly +-50 days even for one row (built 150K: 161 [100, 213]); the sprint rows' CIs also overlap the built row's CI, but the paired differences above are tighter because both rows see the same market days.
- **Recommendation:** do not build a SPRINT mode. If the user wants speed anyway, it is a purchasing choice: accept about 2.5x fees for a 33-43% shorter expected wait on 100K/150K, knowing that the per-attempt pass rate is about 30-40% on recent data, not the 40-50% hoped for. Re-test on fresh data before any build; this window has been used by earlier studies too.

## Top table (JUDGE window, starts 2024-01..2026-10; pre-specified top pick = pick A "cost-capped fastest", chosen on PICK only)

Reset policy = immediate restart on the next trading day after a bust, walking forward through the real days that follow. "Reset" columns are Kaplan-Meier estimates (starts near the end of data are censored); expected days is capped at 250 (conservative against the built row, whose tail is longer). Cost = first-eval price + reset price per extra attempt.

| plan | row | single pass % | P(<=10/20/45/60d) single | reset: exp days [diff CI vs built] | reset: P(<=20/45/60d) | exp attempts | exp cost | cost x built | WIN? |
|---|---|---|---|---|---|---|---|---|---|
| 150K | built N5 C5 | 58.0 | 0/0.7/11.3/20.7 | 161 | 0.7/11.9/22.1 | 1.07 | $389 | 1.00 | - |
| 150K | A: N8 C24 late4 no brake | 37.0 | 2.4/9.5/27.1/32.3 | 91 [-105, -20] | 9.7/31.6/42.6 | 3.55 | $1,020 | 2.63 | no (cost) |
| 100K | built N3 C3 | 65.8 | 0/0/3.5/13.8 | 133 | 0/3.8/14.8 | 1.22 | $327 | 1.00 | - |
| 100K | A: N4 C16 late4 no brake | 38.9 | 2.7/9.4/27.2/32.2 | 89 [-91, +1] | 9.5/32.4/45.6 | 3.87 | $830 | 2.54 | no |
| 50K proxy | built N2 C4 | 46.7 | 0/2.0/14.6/24.8 | 119 | 2.0/15.3/26.7 | 2.06 | $312 | 1.00 | - |
| 50K proxy | A: N4 C4 late4 no brake | 30.4 | 7.4/17.4/28.5/30.4 | 54 [-113, -27] | 21.0/50.8/64.6 | 3.23 | $453 | 1.45 | formal WIN (proxy) |
| 25K proxy | built N1 C2 | 49.5 | 0.4/5.0/21.7/31.5 | 107 | 5.1/22.7/34.9 | 2.01 | $198 | 1.00 | - |
| 25K proxy | A: N2 C3 late2 prop brake | 33.0 | 9.1/18.9/29.6/31.2 | 80 [-57, -2] | 22.7/47.4/54.0 | 5.92 | $514 | 2.60 | no (cost) |

Fees (first eval / reset; 25K from repo D158 `$116 / $81`; others third-party UNVERIFIED from `research_notes/.../practitioner_eval_tactics.md`: 50K $185/$120, 100K $285/$190, 150K $370/$255). Cost sensitivity at 0.5x / 2x is in each plan section; a uniform fee scale does not change the ratios, so the table also shows a "full re-buy" ratio (every restart pays the first-eval price; ratios 3.31 / 3.17 / 1.57 / 2.94 for 150K / 100K / 50K / 25K). If resets were free the sprint would look better; they are not.

## Built-row reproduction (gap)

Single attempt, all starts 2021-10..2026-10, same simulator as pass_faster_v2 analyst 1 (EOD MLL + lock, DLL incl. LucidScale, 40% consistency + 38% day stop, kill distance, room check, D57 shrink, plan per-trade cap, one position, no hedge, 25K DLL $600).

| plan | sim pass % / median d | documented | gap |
|---|---|---|---|
| 150K | 76.4 / 82 | 76.4 / 82 | 0.0 pts / 0 d (exact) |
| 100K | 71.4 / 87 | 71.4 / 87 | 0.0 pts / 0 d (exact) |
| 50K | 54.8 / 53 | 66.3 / 61 | -11.5 pts: PROXY ($100-stop stream; built row uses a $75 stop that cannot be rebuilt) |
| 25K | 53.3 / 45 | 61.8 / 56.5 | -8.5 pts: PROXY, same reason |

Reset-chain cross-check: analyst 1 reported first-pass median 101 d / 1.04 evals for built 150K (resolved starts only); this study's KM version gives about 127 d median / 1.03 attempts on all starts (the KM version counts the censored slow starts, so it reads longer). Time-stop robustness (`timestop_out.md`): resetting the built row at 60 or 90 sessions does not make it faster (150K 149-160 d, 100K 157-189 d vs 161 / 133 with no time-stop), so the comparison is not handicapped by "limbo" accounts.

## Method notes and caveats

- Simulator: `pass_faster_v2/final_local.py` logic plus one extra knob (`gsteps`, late-leg cushion ladder, as in `sizing_search/simlib.py`) and the D166 late-day stream (`sizing_search/streams/late_app.csv`) as the late leg. Per-trade streams only (no minute bars); NOISE is the $100-stop stream (740 trades), CANDACE 310 trades. Win rates per trade are unchanged by any size.
- Grid (per plan): NOISE micros x CANDACE micros up to the per-trade cap (150K N 5-22, C 5-40; 100K N 3-15, C 3-25; 50K N 2-10, C 4-20; 25K N 1-5, C 2-10) x brake {none, built bands, proportional (half size below 50% of MLL cushion, 1 micro below 33%)} x late leg {0, 1x, 2x the D166 option size}. Day lock, profit lock and every Lucid rule as built. The sim does not cap CANDACE micros by the per-trade cap itself; the largest CANDACE sizes stay under it at its median stop.
- Windows: PICK = starts 2021-10..2023-12 with data cut at 2023-12-31 (no look-ahead into the judge window); JUDGE = starts 2024-01..2026-10 (chains may use all days that follow). ALL = whole span.
- Picks (PICK only): A = fastest reset exp-days with PICK cost <= 1.5x built; B = fastest, no cost limit; C = "archetype" (PICK single pass 38-52%, fastest); D = cheapest config that is faster than built on PICK. A is the pre-specified top pick; B-D are exploratory. In 150K B = C, in 50K A = C.
- Bootstrap: circular block bootstrap over start dates, block 120, 2,000 resamples, the same resampled starts for sprint and built (paired). CI is on the difference in capped expected days.
- Selection reuse: the 2024-26 window was already used by earlier pass_faster studies (SYNTHESIS: "used up"). This study picks only on 2021-23, but the judge window is not a fresh sample.
- 25K/50K: proxy stream only; the built proxy rows are weaker than the real built rows (-8 to -11 pts), so a sprint "win" against the proxy built row overstates the gain against the real one. The 50K formal win in particular should be re-run once a $75-stop NOISE stream exists.
- Late leg: UNVERIFIED (held-out PF 1.12, decaying); 25K late leg is inert in the app (D166). Sprint sizes above the D166 option sizes (late 8 on 150K) do not exist in the app.
- Fee prices for 50K-150K are third-party and UNVERIFIED; 25K first price/reset are from repo D158 (the third-party reset price differs: $75-90).

---

# Tables (generated; `analysis_out.md`)

## Calibration of the built rows (single attempt, ALL starts 2021-10..2026-10)

| plan | sim pass % | sim median d | documented pass % / med d | gap pass (pts) | gap med (d) | note |
|---|---|---|---|---|---|---|
| 150K | 76.4 | 82 | 76.4 / 82 | -0.0 | +0 | exact stream |
| 100K | 71.4 | 87 | 71.4 / 87 | +0.0 | +0 | exact stream |
| 50K | 54.8 | 53 | 66.3 / 61 | -11.5 | -8 | PROXY: $100-stop stream (built rows use a $75 stop, not rebuildable) - directional only |
| 25K | 53.3 | 45 | 61.8 / 56.5 | -8.5 | -12 | PROXY: $100-stop stream (built rows use a $75 stop, not rebuildable) - directional only |

## 150K

Fees (first eval / reset, UNVERIFIED for 50K-150K): $370 / $255.  Built row: N5 C5 brake built.

**PICK** (starts 2021-10..2023-12)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 72.8 | 0.7/3.5/15.2/32.5 | 66 | 103 | 82 | 3.6/16.1/35.5 | 1.00 | $370 |
| A: N8 C24 late4 brake:none | 52.3 | 3.8/16.8/48.1/51.6 | 28 | 52 | 37 | 17.4/63.8/78.4 | 1.72 | $553 |
| B: N12 C24 late8 brake:none | 38.6 | 9.5/27.6/38.6/38.6 | 16 | 35 | 30 | 31.3/73.9/84.8 | 2.22 | $680 |
| C: N12 C24 late8 brake:none | 38.6 | 9.5/27.6/38.6/38.6 | 16 | 35 | 30 | 31.3/73.9/84.8 | 2.22 | $680 |
| D: N5 C5 late4 brake:built | 73.5 | 0.4/6.4/25.0/36.9 | 60 | 87 | 72 | 6.6/26.5/39.8 | 1.00 | $370 |

**JUDGE** (starts 2024-01..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 58.0 | 0.0/0.7/11.3/20.7 | 71 | 161 | 210 | 0.7/11.9/22.1 | 1.07 | $389 |
| A: N8 C24 late4 brake:none | 37.0 | 2.4/9.5/27.1/32.3 | 36 | 91 | 70 | 9.7/31.6/42.6 | 3.55 | $1020 |
| B: N12 C24 late8 brake:none | 20.1 | 4.8/10.9/18.7/19.9 | 19 | 99 | 83 | 12.5/32.9/41.4 | 5.64 | $1553 |
| C: N12 C24 late8 brake:none | 20.1 | 4.8/10.9/18.7/19.9 | 19 | 99 | 83 | 12.5/32.9/41.4 | 5.64 | $1553 |
| D: N5 C5 late4 brake:built | 47.4 | 0.0/3.1/15.2/26.8 | 57 | 128 | 105 | 3.2/15.9/28.5 | 1.39 | $469 |

**ALL** (starts 2021-10..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 76.4 | 0.3/1.9/13.0/25.9 | 82 | 146 | 127 | 1.9/13.4/26.8 | 1.03 | $378 |
| A: N8 C24 late4 brake:none | 44.8 | 3.0/12.7/36.3/41.3 | 31 | 72 | 53 | 12.9/44.3/56.5 | 2.66 | $793 |
| B: N12 C24 late8 brake:none | 28.2 | 6.9/18.2/27.4/28.0 | 17 | 72 | 46 | 20.5/49.2/59.1 | 4.11 | $1164 |
| C: N12 C24 late8 brake:none | 28.2 | 6.9/18.2/27.4/28.0 | 17 | 72 | 46 | 20.5/49.2/59.1 | 4.11 | $1164 |
| D: N5 C5 late4 brake:built | 70.4 | 0.2/4.6/19.5/31.2 | 66 | 122 | 95 | 4.6/20.0/32.3 | 1.19 | $418 |

Paired block bootstrap on JUDGE (block 120, 2000 resamples), expected days to first pass with resets (cap 250), sprint minus built:

| pick | built exp days (95% CI) | pick exp days (95% CI) | diff (pick-built) 95% CI | P(pick faster) | cost ratio (reset fees) | cost ratio (full re-buy) | WIN? |
|---|---|---|---|---|---|---|---|
| A | 161 [100, 213] | 91 [60, 131] | -68 [-105, -20] | 0.99 | 2.63 | 3.31 | no |
| B | 161 [100, 213] | 99 [67, 137] | -61 [-106, -14] | 0.99 | 4.00 | 5.26 | no |
| C | 161 [100, 213] | 99 [67, 137] | -61 [-106, -14] | 0.99 | 4.00 | 5.26 | no |
| D | 161 [100, 213] | 128 [84, 170] | -32 [-71, +10] | 0.94 | 1.21 | 1.29 | no |

Cost sensitivity on JUDGE (exp cost to first pass; fee table x0.5 / x1 / x2; plus 'full re-buy' where every restart pays the first-eval price):

| row | x0.5 | x1 | x2 | full re-buy x1 |
|---|---|---|---|---|
| BUILT | $194 | $389 | $777 | $397 |
| A | $510 | $1020 | $2041 | $1314 |
| B | $776 | $1553 | $3105 | $2086 |
| C | $776 | $1553 | $3105 | $2086 |
| D | $234 | $469 | $937 | $513 |

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.0x built: N6 C5 late0 brake:built: JUDGE exp days 161 vs built 161, pass 58.0%, cost $389 vs $389; on PICK it had exp days 103 (built 103)

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.5x built: N5 C5 late4 brake:none: JUDGE exp days 96 vs built 161, pass 54.9%, cost $513 vs $389; on PICK it had exp days 81 (built 103)

Grid: 575 configs; faster than built on reset exp-days in BOTH eras: 269; of those also cost <= 1.5x built in both eras: 72.

## 100K

Fees (first eval / reset, UNVERIFIED for 50K-150K): $285 / $190.  Built row: N3 C3 brake built.

**PICK** (starts 2021-10..2023-12)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 68.9 | 0.0/1.1/7.3/16.5 | 79 | 98 | 92 | 1.1/7.7/17.9 | 1.04 | $293 |
| A: N4 C16 late4 brake:none | 50.6 | 5.3/16.5/41.5/47.3 | 29 | 52 | 41 | 17.2/55.8/75.5 | 1.76 | $430 |
| B: N10 C25 late4 brake:none | 26.3 | 10.2/22.5/26.3/26.3 | 12 | 36 | 30 | 31.8/67.9/81.7 | 2.78 | $622 |
| C: N8 C16 late4 brake:none | 40.4 | 6.2/24.7/40.0/40.2 | 18 | 38 | 31 | 27.9/67.4/79.5 | 5.06 | $1056 |
| D: N3 C3 late2 brake:built | 73.1 | 0.0/1.5/15.0/26.9 | 74 | 89 | 81 | 1.5/15.9/29.1 | 1.00 | $285 |

**JUDGE** (starts 2024-01..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 65.8 | 0.0/0.0/3.5/13.8 | 88 | 133 | 112 | 0.0/3.8/14.8 | 1.22 | $327 |
| A: N4 C16 late4 brake:none | 38.9 | 2.7/9.4/27.2/32.2 | 33 | 89 | 67 | 9.5/32.4/45.6 | 3.87 | $830 |
| B: N10 C25 late4 brake:none | 13.9 | 5.1/9.8/13.9/13.9 | 15 | 84 | 70 | 11.7/33.0/44.4 | 5.68 | $1175 |
| C: N8 C16 late4 brake:none | 21.4 | 4.1/10.4/19.3/21.0 | 21 | 99 | 86 | 11.8/28.5/37.9 | 4.99 | $1042 |
| D: N3 C3 late2 brake:built | 55.7 | 0.0/0.3/12.5/27.7 | 61 | 105 | 86 | 0.3/13.1/29.6 | 1.44 | $369 |

**ALL** (starts 2021-10..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 71.4 | 0.0/0.5/5.2/14.9 | 87 | 128 | 108 | 0.5/5.3/15.5 | 1.22 | $327 |
| A: N4 C16 late4 brake:none | 44.0 | 3.8/12.5/33.5/38.8 | 32 | 71 | 53 | 12.7/41.5/57.4 | 2.90 | $647 |
| B: N10 C25 late4 brake:none | 19.3 | 7.3/15.3/19.3/19.3 | 13 | 65 | 49 | 20.2/46.9/59.2 | 4.46 | $943 |
| C: N8 C16 late4 brake:none | 29.7 | 5.0/16.6/28.4/29.4 | 19 | 73 | 52 | 18.6/44.2/55.1 | 3.79 | $816 |
| D: N3 C3 late2 brake:built | 70.5 | 0.0/0.8/13.6/27.3 | 69 | 107 | 86 | 0.8/13.9/28.3 | 1.28 | $338 |

Paired block bootstrap on JUDGE (block 120, 2000 resamples), expected days to first pass with resets (cap 250), sprint minus built:

| pick | built exp days (95% CI) | pick exp days (95% CI) | diff (pick-built) 95% CI | P(pick faster) | cost ratio (reset fees) | cost ratio (full re-buy) | WIN? |
|---|---|---|---|---|---|---|---|
| A | 133 [87, 183] | 89 [58, 128] | -43 [-91, +1] | 0.97 | 2.54 | 3.17 | no |
| B | 133 [87, 183] | 84 [57, 120] | -49 [-95, -14] | 1.00 | 3.59 | 4.65 | no |
| C | 133 [87, 183] | 99 [69, 136] | -34 [-82, +2] | 0.96 | 3.18 | 4.08 | no |
| D | 133 [87, 183] | 105 [73, 142] | -29 [-71, -1] | 0.98 | 1.13 | 1.18 | WIN |

Cost sensitivity on JUDGE (exp cost to first pass; fee table x0.5 / x1 / x2; plus 'full re-buy' where every restart pays the first-eval price):

| row | x0.5 | x1 | x2 | full re-buy x1 |
|---|---|---|---|---|
| BUILT | $164 | $327 | $655 | $348 |
| A | $415 | $830 | $1661 | $1103 |
| B | $587 | $1175 | $2350 | $1620 |
| C | $521 | $1042 | $2084 | $1421 |
| D | $184 | $369 | $738 | $411 |

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.0x built: N3 C3 late0 brake:none: JUDGE exp days 153 vs built 133, pass 66.5%, cost $326 vs $327; on PICK it had exp days 95 (built 98)

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.5x built: N3 C8 late2 brake:none: JUDGE exp days 94 vs built 133, pass 55.6%, cost $472 vs $327; on PICK it had exp days 90 (built 98)

Grid: 440 configs; faster than built on reset exp-days in BOTH eras: 264; of those also cost <= 1.5x built in both eras: 24.

## 50K (PROXY $100-stop stream, directional)

Fees (first eval / reset, UNVERIFIED for 50K-150K): $185 / $120.  Built row: N2 C4 brake built.

**PICK** (starts 2021-10..2023-12)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 61.2 | 0.9/3.5/27.1/41.0 | 48 | 88 | 69 | 3.6/28.8/44.4 | 1.36 | $228 |
| A: N4 C4 late4 brake:none | 49.5 | 12.1/26.3/44.6/49.5 | 19 | 37 | 35 | 32.2/66.7/84.6 | 1.87 | $290 |
| B: N4 C12 late4 brake:none | 36.4 | 14.4/27.2/36.4/36.4 | 13 | 33 | 28 | 35.7/78.0/88.4 | 4.11 | $558 |
| C: N4 C4 late4 brake:none | 49.5 | 12.1/26.3/44.6/49.5 | 19 | 37 | 35 | 32.2/66.7/84.6 | 1.87 | $290 |
| D: N2 C4 late2 brake:prop | 73.5 | 2.2/11.7/35.5/48.1 | 47 | 69 | 59 | 12.0/37.4/51.8 | 1.03 | $188 |

**JUDGE** (starts 2024-01..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 46.7 | 0.0/2.0/14.6/24.8 | 59 | 119 | 90 | 2.0/15.3/26.7 | 2.06 | $312 |
| A: N4 C4 late4 brake:none | 30.4 | 7.4/17.4/28.5/30.4 | 18 | 54 | 44 | 21.0/50.8/64.6 | 3.23 | $453 |
| B: N4 C12 late4 brake:none | 23.8 | 7.5/14.3/23.8/23.8 | 17 | 54 | 44 | 20.9/51.8/64.1 | 4.12 | $559 |
| C: N4 C4 late4 brake:none | 30.4 | 7.4/17.4/28.5/30.4 | 18 | 54 | 44 | 21.0/50.8/64.6 | 3.23 | $453 |
| D: N2 C4 late2 brake:prop | 52.8 | 1.6/5.8/27.0/37.0 | 45 | 94 | 70 | 5.9/28.2/40.8 | 1.98 | $303 |

**ALL** (starts 2021-10..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 54.8 | 0.4/2.6/20.0/31.9 | 53 | 109 | 85 | 2.7/20.6/33.1 | 1.72 | $271 |
| A: N4 C4 late4 brake:none | 38.7 | 9.4/21.3/35.5/38.7 | 18 | 48 | 40 | 25.6/56.4/71.7 | 2.66 | $384 |
| B: N4 C12 late4 brake:none | 29.3 | 10.5/20.0/29.3/29.3 | 15 | 46 | 36 | 27.1/61.5/73.2 | 3.29 | $460 |
| C: N4 C4 late4 brake:none | 38.7 | 9.4/21.3/35.5/38.7 | 18 | 48 | 40 | 25.6/56.4/71.7 | 2.66 | $384 |
| D: N2 C4 late2 brake:prop | 67.3 | 1.8/8.4/30.7/41.9 | 49 | 89 | 67 | 8.5/31.4/44.0 | 1.58 | $255 |

Paired block bootstrap on JUDGE (block 120, 2000 resamples), expected days to first pass with resets (cap 250), sprint minus built:

| pick | built exp days (95% CI) | pick exp days (95% CI) | diff (pick-built) 95% CI | P(pick faster) | cost ratio (reset fees) | cost ratio (full re-buy) | WIN? |
|---|---|---|---|---|---|---|---|
| A | 119 [77, 169] | 54 [41, 66] | -67 [-113, -27] | 1.00 | 1.45 | 1.57 | WIN |
| B | 119 [77, 169] | 54 [42, 67] | -66 [-114, -20] | 1.00 | 1.79 | 2.00 | no |
| C | 119 [77, 169] | 54 [41, 66] | -67 [-113, -27] | 1.00 | 1.45 | 1.57 | WIN |
| D | 119 [77, 169] | 94 [63, 134] | -24 [-67, +6] | 0.89 | 0.97 | 0.96 | no |

Cost sensitivity on JUDGE (exp cost to first pass; fee table x0.5 / x1 / x2; plus 'full re-buy' where every restart pays the first-eval price):

| row | x0.5 | x1 | x2 | full re-buy x1 |
|---|---|---|---|---|
| BUILT | $156 | $312 | $624 | $381 |
| A | $226 | $453 | $906 | $598 |
| B | $280 | $559 | $1119 | $762 |
| C | $226 | $453 | $906 | $598 |
| D | $151 | $303 | $606 | $367 |

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.0x built: N2 C4 late2 brake:prop: JUDGE exp days 94 vs built 119, pass 52.8%, cost $303 vs $312; on PICK it had exp days 69 (built 88)

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.5x built: N4 C4 late4 brake:none: JUDGE exp days 54 vs built 119, pass 30.4%, cost $453 vs $312; on PICK it had exp days 37 (built 88)

Grid: 377 configs; faster than built on reset exp-days in BOTH eras: 235; of those also cost <= 1.5x built in both eras: 62.

## 25K (PROXY $100-stop stream, directional)

Fees (first eval / reset, UNVERIFIED for 50K-150K): $116 / $81.  Built row: N1 C2 brake built.

**PICK** (starts 2021-10..2023-12)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 55.0 | 1.5/5.1/34.9/46.8 | 39 | 81 | 60 | 5.2/37.1/50.5 | 1.45 | $153 |
| A: N2 C3 late2 brake:prop | 46.6 | 17.2/31.8/41.0/43.5 | 14 | 36 | 30 | 37.2/70.5/81.7 | 1.84 | $184 |
| B: N3 C6 late2 brake:none | 28.9 | 17.2/26.9/28.9/28.9 | 10 | 33 | 25 | 44.0/74.4/83.6 | 3.17 | $292 |
| C: N3 C6 late2 brake:prop | 42.4 | 17.0/29.8/39.7/41.7 | 13 | 35 | 27 | 38.9/72.3/83.0 | 2.61 | $246 |
| D: N1 C3 late1 brake:prop | 51.7 | 5.3/20.5/46.4/50.8 | 25 | 59 | 42 | 21.0/53.7/66.5 | 1.46 | $154 |

**JUDGE** (starts 2024-01..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 49.5 | 0.4/5.0/21.7/31.5 | 48 | 107 | 80 | 5.1/22.7/34.9 | 2.01 | $198 |
| A: N2 C3 late2 brake:prop | 33.0 | 9.1/18.9/29.6/31.2 | 18 | 80 | 50 | 22.7/47.4/54.0 | 5.92 | $514 |
| B: N3 C6 late2 brake:none | 15.3 | 7.4/12.6/15.3/15.3 | 12 | 85 | 63 | 19.8/41.9/48.8 | 7.34 | $630 |
| C: N3 C6 late2 brake:prop | 19.0 | 8.2/14.3/18.6/18.9 | 13 | 86 | 65 | 18.3/39.8/47.9 | 7.59 | $649 |
| D: N1 C3 late1 brake:prop | 46.7 | 4.7/12.2/33.9/40.9 | 33 | 85 | 55 | 12.4/40.4/53.1 | 3.26 | $299 |

**ALL** (starts 2021-10..2026-10)

| row | pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |
|---|---|---|---|---|---|---|---|---|
| BUILT | 53.3 | 0.9/5.0/27.5/38.2 | 45 | 99 | 77 | 5.1/28.2/40.3 | 1.73 | $175 |
| A: N2 C3 late2 brake:prop | 39.0 | 12.6/24.5/34.6/36.6 | 16 | 60 | 38 | 28.7/57.2/66.1 | 4.13 | $370 |
| B: N3 C6 late2 brake:none | 21.2 | 11.7/18.8/21.2/21.2 | 10 | 62 | 39 | 30.0/54.8/63.1 | 5.51 | $481 |
| C: N3 C6 late2 brake:prop | 29.2 | 12.1/21.1/27.8/28.8 | 13 | 64 | 42 | 27.0/52.6/62.0 | 5.34 | $468 |
| D: N1 C3 late1 brake:prop | 50.7 | 5.0/15.8/39.4/46.2 | 30 | 70 | 50 | 16.0/45.0/58.0 | 2.44 | $233 |

Paired block bootstrap on JUDGE (block 120, 2000 resamples), expected days to first pass with resets (cap 250), sprint minus built:

| pick | built exp days (95% CI) | pick exp days (95% CI) | diff (pick-built) 95% CI | P(pick faster) | cost ratio (reset fees) | cost ratio (full re-buy) | WIN? |
|---|---|---|---|---|---|---|---|
| A | 107 [69, 152] | 80 [46, 122] | -27 [-57, -2] | 0.99 | 2.60 | 2.94 | no |
| B | 107 [69, 152] | 85 [51, 127] | -22 [-52, +1] | 0.95 | 3.18 | 3.65 | no |
| C | 107 [69, 152] | 86 [53, 128] | -20 [-51, +4] | 0.91 | 3.28 | 3.77 | no |
| D | 107 [69, 152] | 85 [51, 127] | -21 [-50, -0] | 0.98 | 1.51 | 1.62 | no |

Cost sensitivity on JUDGE (exp cost to first pass; fee table x0.5 / x1 / x2; plus 'full re-buy' where every restart pays the first-eval price):

| row | x0.5 | x1 | x2 | full re-buy x1 |
|---|---|---|---|---|
| BUILT | $99 | $198 | $396 | $233 |
| A | $257 | $514 | $1029 | $686 |
| B | $315 | $630 | $1260 | $852 |
| C | $325 | $649 | $1299 | $880 |
| D | $150 | $299 | $598 | $378 |

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.0x built: N1 C2 late0 brake:none: JUDGE exp days 106 vs built 107, pass 50.6%, cost $196 vs $198; on PICK it had exp days 81 (built 81)

JUDGE-aware oracle (overfit upper bound, not a pick), cost <= 1.5x built: N1 C4 late1 brake:prop: JUDGE exp days 73 vs built 107, pass 43.1%, cost $279 vs $198; on PICK it had exp days 52 (built 81)

Grid: 314 configs; faster than built on reset exp-days in BOTH eras: 189; of those also cost <= 1.5x built in both eras: 5.


## Time-stop robustness (timestop_out.md)

| plan | row | T | JUDGE exp days | JUDGE P(<=60d) | JUDGE exp attempts | JUDGE exp cost | ALL exp days |
|---|---|---|---|---|---|---|---|
| 150K | BUILT | none | 161 | 22.1 | 1.07 | $389 | 146 |
| 150K | BUILT | 90 | 149 | 22.1 | 5.12 | $1422 | 135 |
| 150K | BUILT | 60 | 160 | 22.1 | 5.07 | $1409 | 146 |
| 150K | A | none | 91 | 42.6 | 3.55 | $1020 | 72 |
| 150K | A | 90 | 91 | 42.6 | 3.55 | $1020 | 72 |
| 150K | A | 60 | 93 | 42.6 | 3.62 | $1038 | 73 |
| 100K | BUILT | none | 133 | 14.8 | 1.22 | $327 | 128 |
| 100K | BUILT | 90 | 157 | 14.8 | 3.65 | $788 | 147 |
| 100K | BUILT | 60 | 189 | 14.8 | 5.76 | $1190 | 186 |
| 100K | A | none | 89 | 45.6 | 3.87 | $830 | 71 |
| 100K | A | 90 | 89 | 45.6 | 3.87 | $830 | 71 |
| 100K | A | 60 | 92 | 45.6 | 3.97 | $849 | 75 |
| 50K | BUILT | none | 119 | 26.7 | 2.06 | $312 | 109 |
| 50K | BUILT | 90 | 124 | 26.7 | 2.28 | $338 | 116 |
| 50K | BUILT | 60 | 139 | 26.7 | 2.99 | $424 | 130 |
| 50K | A | none | 54 | 64.6 | 3.23 | $453 | 48 |
| 50K | A | 90 | 54 | 64.6 | 3.23 | $453 | 48 |
| 50K | A | 60 | 54 | 64.6 | 3.23 | $453 | 48 |
| 25K | BUILT | none | 107 | 34.9 | 2.01 | $198 | 99 |
| 25K | BUILT | 90 | 112 | 34.9 | 2.26 | $218 | 102 |
| 25K | BUILT | 60 | 122 | 34.9 | 3.10 | $286 | 114 |
| 25K | A | none | 80 | 54.0 | 5.92 | $514 | 60 |
| 25K | A | 90 | 80 | 54.0 | 5.92 | $514 | 60 |
| 25K | A | 60 | 80 | 54.0 | 5.94 | $516 | 60 |

## Core-only (no late leg) cost-capped picks (core_only_out.md)

| plan | core-only pick | PICK exp days (built) | JUDGE exp days (built) | JUDGE pass % (built) | JUDGE cost (built) | cost ratio |
|---|---|---|---|---|---|---|
| 150K | N10 C5 brake no | 73 (103) | 134 (161) | 29.9 (58.0) | $743 ($389) | 1.91 |
| 100K | N6 C8 brake yes | 64 (98) | 110 (133) | 39.4 (65.8) | $670 ($327) | 2.05 |
| 50K | N3 C12 brake no | 45 (88) | 93 (119) | 33.9 (46.7) | $477 ($312) | 1.53 |
| 25K | N2 C3 brake no | 43 (81) | 80 (107) | 21.7 (49.5) | $315 ($198) | 1.59 |
