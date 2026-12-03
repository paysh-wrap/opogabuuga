# sizing_search: can a sizing-only schedule pass Lucid Pro evals faster than the built fast-pass rows? (research only, 2026-12-03)

**Answer: no.** 6,250 unique sizing variants (150K 3,077 / 100K 1,280 / 50K 1,424 / 25K 469): none is faster than the built row AND holds pass % on held-out 2024-26. UNVERIFIED research; no app code, config or commit touched.

## Setup and calibration (read first)
- The 1-minute `days.pkl` is gone, so `sim150.py` (account logic unchanged: EOD MLL + lock, DLL + LucidScale, C40 + 38 % day stop, kill distance, room check, D57 shrink, 1 position, no hedge) is loaded from source with the data hooks patched (`simlib.py`): calendar = business days minus NYSE holidays, price proxy for the min-stop check, NOISE/CANDACE/late-leg streams from the repo CSVs.
- Calibration vs documented built rows (ALL 5y pass / median days): 150K 74.1 / 81 (doc 74.4 / 80), 100K 71.6 / 88 (doc 71.4 / 87); judge 57.0 / 65.9 (doc 57.3 / 65.8). D166 late-leg rows: 150K 70.5 / 64 / 47.8 (doc 70.6 / 64 / 47.8), 100K 70.4 / 69 / 55.8 (doc 70.5 / 69 / 55.7). Gap <= 0.5 pt, <= 1 day.
- **25K / 50K are NOT comparable with the built rows**: those use a $75-stop NOISE stream that cannot be rebuilt without minute bars. They were searched at the exact $100-stop stream (reproduces smaller_plans rows within 0.5 pt) and compared with a stop-100 anchor (25K 53.2 %, 50K 54.7 %, far below the built 61.8 % / 66.3 %). Their results show lever direction only.
- Windows: PICK = starts 2021-10..2023-12 (selection), JUDGE = starts 2024-01..2026-10 (decides), ALL = 5y. p45 / p60 = share of ALL starts that pass within 45 / 60 trading days (not of passers).
- Selection: PICK pass >= anchor PICK pass and PICK P(<=60d) > anchor. WIN = JUDGE pass >= anchor, JUDGE P(<=60d) up, JUDGE median down, ALL pass >= max(70 %, anchor) on 100K/150K. A tolerance-3-pt version is also shown.
- Note: even the built rows are below 70 % on JUDGE (150K 57.0, 100K 65.9); the 70 % floor only holds on the 5y ALL window.

## Levers searched (every variant counted)
s1 NOISE size 1..+2 and cushion ladders (1- and 2-step, thresholds 15-100 % of MLL); s2 CANDACE size, ladders, grow (+1 per MLL/6, /3, /2); s3 day lock 0.3-0.9, NOISE only or NOISE + CANDACE; s4 front-load then protect (N+1/+2 until 25-80 % of target is banked, then cap); s5 D166 late-day leg 0-6 micros x brake cushion; s6 near-target taper; combo: pairs of the top-5 of each family + triples of the best singles. Distance-to-target / one-day<=38 % sizing = s4 + s6 + the N / nc caps (the 38 % day stop already caps a day's gain in the sim; day-stop-hit share of passers is reported below). Late leg shown separately (UNVERIFIED, decaying edge). NOISE stop and lock were not varied (only the $100 stream exists).

## Result: built vs best PICK-selected row (pass % / P(<=45d) / P(<=60d) / median d / p75 d)
| plan | row | ALL | JUDGE 2024-26 | verdict |
|---|---|---|---|---|
| 150K | built (D163) | 74.1 / 13.2 / 25.8 / 81 / 191 | 57.0 / 11.1 / 20.9 / 71 / 183 | day-stop-hit share of passers 59 % |
| 150K | best by PICK, core only (cb 2250>1, nc 4) | 66.9 / 13.8 / 26.4 / 72 / 153 | 41.3 / 11.2 / 21.2 / 60 / 76 | NO: pass -16 judge |
| 150K | best by PICK incl. late leg 6 micros | 72.4 / 26.5 / 36.2 / 60 / 137 | 51.4 / 20.8 / 30.2 / 52 / 74 | NO: pass -5.6 judge, below 70 on judge |
| 150K | D166 late leg 4x (built option) | 70.5 / 19.7 / 31.8 / 64 / 142 | 47.8 / 15.4 / 27.1 / 57 / 75 | known: pass -9 judge |
| 100K | built | 71.6 / 5.1 / 14.6 / 88 / 128 | 65.9 / 3.4 / 13.2 / 90 / 126 | day-stop share 25 % |
| 100K | best by PICK, core only (N5 C5 ladders) | 56.6 / 19.9 / 31.4 / 56 / 94 | 38.8 / 13.2 / 22.9 / 54 / 78 | NO: pass -27 judge |
| 100K | best by PICK incl. late leg | 58.5 / 26.1 / 33.8 / 50 / 103 | 40.7 / 16.9 / 22.6 / 51 / 116 | NO |
| 100K | D166 late leg 2x (built option) | 70.4 / 13.2 / 26.9 / 69 / 107 | 55.8 / 11.9 / 26.8 / 62 / 81 | known: pass -10 judge |

PICK-feasible-and-faster candidates that are JUDGE-confirmed at zero tolerance: **0 of 533 (150K core), 0 of 103 (100K core)**, and 0 with the late leg. Of the top 20 by PICK, 0 confirm at tolerance 3 pt. The 2021-23 era rewards bigger size; the same sizes lose 15-27 pts of pass in 2024-26. Exhaustive JUDGE-aware search (an overfit upper bound, NOT a pick) finds only +0.3 to +2 pt P(<=60d) with no real median gain (150K `nb 2250>3, 1800>1`: 77.1 / 26.1 / median 87, slower; 100K `nc 4, cb 3000>3, 900>2`: 71.7 / 17.2 / median 87), i.e. noise-level.

## 25K / 50K (proxy, stop $100; not comparable with built)
- 50K: sizes with N3 + late leg 2 micros are best by PICK and hold on JUDGE versus the stop-100 anchor (63.1 / 37.4 / 47.2 / 40 vs 54.7 / 19.7 / 30.8 / 54; judge 53.4 vs 46.5), but 63.1 % is BELOW the documented built 66.3 %, so it is not a win against the real built row.
- 25K: only the late leg (1 micro) + day lock 0.3 improves speed (P(<=60d) 47.9 vs 37.7, median 35 vs 45, pass +0.6, judge 49.0 vs 49.6); again stop-100 anchor only, D166 already marked the 25K late leg inert.
- Core-only 25K / 50K levers (day lock 0.3: +0.6 pt pass, +1.5 pt P(<=60d)) are the only tiny positive effects found; same as the other analyst.

## Win rate and consistency
Per-trade win rate is unchanged by any lever here: NOISE $100 stop 43.4 % (740 trades), CANDACE 39.7 % (310), late leg 50.5 %. Consistency breach: 40 % consistency is enforced in the sim (pass is withheld until best day <= 40 % of profit; day stop 38 %), so a breach cannot occur; the cost shows up as the share of passers that hit the day stop (150K 59 %, 100K 25 %, 50K 37 %, 25K 51 % for the built/anchor rows).

## Open flag
Another researcher reports official Lucid text showing no eval consistency rule (repo D138/D158/D187 say 40 % is CONFIRMED). Not used: all Lucid rules stayed on. The other analyst measured the no-consistency upside separately (`../RESULTS.md`).

## Files
`simlib.py` calibrated simulator (`python3 simlib.py` prints the calibration) - `search.py` stages (run from backend/ with PYTHONPATH=.) - `report.py`, `analyze2.py` tables (`tables.md`) - `results.json` all 6,250 evaluations - `streams/` NOISE and late-leg input CSVs (stop 75 derived by truncation, unused in results).
