# jHEXI Asia gold ORB: effect on Lucid Pro EVAL pass rate and speed (UNVERIFIED)

Script: `asia_pass_impact.py` (this folder; reuses `yt_bt.asia_orb`, `session21/pro_rules/sim2.sim_path`). No app code changed.

## Setup
- Asia leg: MGC, 1h-range proxy (range = the 18:00 hourly bar), entry on 1h close outside, stop = range midpoint, 2R, flat 01:00, 1 micro, $3.60 RT cost. Rebuilt: 458 trades over 2.4 y, win 40.4%, +$5,253 total, mean +$11.5/trade, PF 1.23. Risk per micro: median $83, mean $121, max $1,113. Trades fall on Tue-Fri trading days (Sunday and Friday-evening sessions excluded), placed BEFORE the NY trades of the same Lucid day.
- NY leg: `session20/strategy_review/streams_BASE.csv` (NOISE MNQ, 2021-10..2026-10), plan `regular` contracts from the Pro yamls. Plan rules from `lucid_pro_*k.yaml` via `sim2` (EOD MLL + lock, DLL with LucidScale, 40% consistency, day stop 38%, kill distance, room check). 1,000 block-bootstrap eval starts (10-day blocks).
- Asia days are bootstrapped independently of NY days (no correlation measured; Asia data is only 2.4 y and a different data source). Yahoo data, unrolled continuous futures.
- Simplification: the NY baseline here has NO D57 shrink and NO drawdown brake (not rebuildable: its price pickle is gone), so baseline pass is lower than `eval_odds.yaml` (e.g. 25K all 46% here vs 57% in yaml). Read the DELTAS, not the absolute levels. Variants: Asia full sample, Asia in-sample only (before 2026-02-02, PF 1.07, the pessimistic edge), and Asia risk cap 25% of DLL (skip trade if stop risk > 25% DLL; 1 micro cannot be shrunk).

## Results (era = all 2021-10..2026-10; pass % / bust % / median days to pass)
| Plan | NY only | NY + Asia | NY + Asia (IS edge only) | NY + Asia, risk cap 25% DLL |
|---|---|---|---|---|
| 25K | 46 / 54 / 49 | 31 / 69 / 28 | 34 / 66 / 39 | 41 / 59 / 38 |
| 50K | 60 / 40 / 72 | 46 / 54 / 38 | 48 / 52 / 54 | 49 / 51 / 44 |
| 100K | 75 / 22 / 156 | 63 / 37 / 87 | 64 / 35 / 131 | 62 / 38 / 97 |
| 150K | 79 / 16 / 161 | 68 / 32 / 92 | 69 / 29 / 141 | 67 / 33 / 97 |

Last-12-months era (j) shows the same direction: pass falls 8-10 pts on every plan (e.g. 25K 35 -> 26.5, 150K 71 -> 63), bust rises similarly.

## Reading
- Pass rate gets WORSE on every plan size (-10 to -15 pts), bust rises by the same amount. Median days to pass drops (49 -> 28 on 25K), but that is partly survivorship: only the fast, lucky paths pass. Fewer slow passes, more early busts.
- Why: the leg has a thin edge (about +$11 per trade, +0.1R) against large per-trade variance (stop median $83, tail $1,100 per micro), and 1 micro does not scale with plan size. It also adds a second loss source per day that eats DLL/MLL room before NY opens, and day-order matters: an Asia loss shrinks NY room (room check skips or shrinks NY trades), while a large Asia win consumes the 40% / 38% consistency day budget.
- The 25%-of-DLL cap helps only on 25K/50K (trims the fat-loss tail: 25K bust 69 -> 59) but never restores the NY-only result. On 100K/150K it is a no-op (cap > nearly every stop).
- If the Asia edge is only the in-sample PF 1.07, the harm is slightly smaller but still negative.

## Uncertainty
Yahoo unrolled data, 1h proxy (not the 30m/5m range), 2.4 y only, edge partly 2026 gold regime, independence assumed, NY baseline without shrink/brake. Direction (worse) is consistent across 4 plans, 2 eras and 3 variants, so it is robust to those; the exact points are not.

## Recommendation
Do not add as an EVAL pass tool. If wanted at all, test on FUNDED (where a thin positive-expectancy leg adds payout rather than risking the eval) after re-measuring on MGC.v.0 with correct 30m/5m data and with the real NY stream incl. D57 shrink.
