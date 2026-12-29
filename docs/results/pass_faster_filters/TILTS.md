# Size tilts: per-day NOISE size multiplier (research only, 2026-12-04)

UNVERIFIED research, follow-up to RESULTS.md. No app code, config or commit touched. Scripts: `tiltlib.py` (features + sim patch), `tilt_stage.py` (pick ranking, freeze, judge test, Holm), `tilt_checks.py` (controls). Logs: `tilt_stageA_log.json` (all 35 configs), `tilt_frozen.json` (written before any judge number), `tilt_stageB_results.json`, `tilt_checks.json`. Data: daily Yahoo bars in `data/` (QQQ, ^VIX, ^VXN, ^VIX3M, NQ=F, GC=F).

## Plain-English answer

- **One tilt passes the formal win rule, on 100K only, and it is provisional.** "RSI5 < 30 x0.5, RSI5 > 70 x1.5" (NOISE size halves after oversold days and grows 1.5x after overbought days; the Wilder RSI(5) of QQQ at the prior close) on the 100K row, judge window 2024-26: P(pass <= 60 d) 15.0 -> 22.3 (+7.3, CI lower +2.3), P(<= 45 d) +2.6 (CI lower +0.2), pass rate +0.2 (CI lower -0.9, floor is -2), Holm p 0.026 over 8 tests. Win rate per trade is unchanged (all trades kept). Pick window agrees in sign (+6.8 P60, +0.6 pass).
- **It fails on 150K:** pass -5.1 (CI lower -13.6), so it is not a clean win for both built rows. P(<=60) there is +2.0 [+0.5, ...] and Holm 0.026, but the pass floor fails.
- **Why I do not call it proven:**
  - It has the OPPOSITE sign of the paper (paper: low RSI is better, tilt up at RSI5 < 30). The paper-sign version loses badly (100K judge P60 -6.0, pass -5.1; 150K P60 -7.9, pass -16.9). A sign that flips versus the source and was found by search among 35 configs (7 qualified on pick) is a data-mining candidate, not a mechanism.
  - Built 100K pass is only 71.4% and the statistician gate asks for a 75% point and P(pass>=70) >= 0.8 in both windows. This tilt reaches 72.1% (judge), so it fails that stricter gate. The 2024-26 window is also partly burned by earlier studies.
  - Holm covers only the 4 frozen tilts x 2 plans, not the 35 tried. The full family's multiple-testing would be larger.
- **It is not just "bigger size".** Uniform NOISE size-ups on 100K (3 -> 4 micros every day) give P60 +9.8 but pass -22.9 (a move along the old frontier). The RSI5 tilt gets P60 +7.3 with pass +0.2, so it sits above that line. Average multiplier is only 1.07 (337 up days, 165 down days of 1,252); the up days use 4 micros instead of 3, within the plan per-trade cap.
- **Other frozen tilts:**
  - VIX/VIX3M < 0.9 x1.5: speed up on both plans but pass -7.4 (150K) and -16.9 (100K): fail.
  - Inverse-vol grow-only (>= 1): the best pick result (100K P60 +17.7 on pick) and still +9.9 on the judge window with Holm 0.026, but pass -15.0 on 100K (CI lower -42.9) and 150K is negative: fail.
  - NR7 x1.5: small, CI includes 0, Holm 0.36-0.51: fail.
- **Items that did not qualify on pick:** NR4 (gain only with x2.0 and pass -11.9 on 100K), trend-day shrink (no effect), trend-day skip (pick P60 -6.0 on 150K, win rate fine), 3rd-Friday opex (no effect), RSI5 > 80 skip (lowers NOISE win rate in pick: dropped), VIX/VIX3M > 1 shrink (no effect), direct-vol (opposite of inverse-vol: pass -7 to -24 on 100K). The paper's inverse-vol and RSI signs are therefore not supported here; only the opposite-sign RSI5 and a calm-vol grow-only tilt showed speed.
- **Recommendation:** do not build. If the user wants to follow it, re-test the RSI5 tilt on 100K on fresh data (2026-11 on or a paper run) with the sign and thresholds frozen first (30/70, x0.5/x1.5), and treat it as a size-tilt feature that needs a 100K-only app change and its own approval.

## Method

- **Tilt mechanism:** the sim's NOISE base size N is replaced per day by max(1, round(N x m)) before the existing grow and brake logic. Plan per-trade cap (CAP_TRADE // risk), D57 shrink, room check, DLL, kill distance, 38% day stop, consistency and one-position rules are unchanged, so a tilt can never exceed the plan caps (it can exceed the built row's own N on up days; shrink-only variants were tried too). CANDACE is not tilted. A tilt of 1.0 on every day reproduces the built rows exactly.
- **Reproduction:** 150K 76.4% / 82 d and 100K 71.4% / 87 d before and after the patch (printed by `tilt_checks.py` base runs and verified in the session).
- **Features (all from the prior close):** Wilder RSI(5) of QQQ; NR4/NR7 (prior day range is the narrowest of the last 4 / 7); prior trend day (open in bottom 15% and close in top 15%, range above its 14-day mean, or the mirror); inverse-vol ratio = expanding median of 14-day return stdev (causal, from 60 days) / current 14-day stdev; VIX / VIX3M at prior close; third-Friday option expiry flag.
- **Protocol:** all 35 configs ranked on PICK starts (2021-10..2023-12) on built 150K and 100K; keep configs with P(<=60) up and pass not lower on both plans; best per family; at most 5 (only 4 families qualified). Judge: starts 2024-01..2026-10 with >= 60 d left, paired block bootstrap, block 120, 5,000 resamples, Holm on the one-sided P(<=60) p-values across 4 tilts x 2 plans.
- **Win rate:** tilts keep every trade, so per-trade win rate and trade count are identical to the built row (stated, not re-measured); skip variants were checked with the win-rate gate on pick (RSI5>80 skip failed it).

## Top table (judge window 2024-01..2026-10)

WIN here = pass point >= 0 with paired CI lower >= -2, P(<=60) CI lower > 0, P(<=45) and P(<=60) point > 0, Holm p < 0.05, win rate not lower.

| frozen tilt (picked on PICK) | plan | judge base pass / P45 / P60 | dPass [CI] | dP(<=45) [CI] | dP(<=60) [CI] | Holm p | pick dP60 / dPass | WR | verdict |
|---|---|---|---|---|---|---|---|---|---|
| inv-vol grow-only (>=1) | 150K | 63.4 / 12.4 / 22.6 | -2.3 [-8.1, +1.6] | -1.1 [-4.5, +0.9] | -1.4 [-9.8, +4.3] | 0.632 | +3.5 / +0.8 | unchanged | no: pass gate, speed gate, Holm |
| inv-vol grow-only (>=1) | 100K | 71.9 / 3.9 / 15.0 | -15.0 [-42.9, +0.0] | +6.2 [+0.8, +14.6] | +9.9 [+2.2, +21.4] | 0.026 | +17.7 / +2.5 | unchanged | no: pass gate |
| VIX/VIX3M<0.9 x1.5 | 150K | 63.4 / 12.4 / 22.6 | -7.4 [-13.5, -2.2] | +2.6 [+0.6, +6.2] | +3.4 [+1.1, +7.0] | 0.021 | +1.4 / +1.8 | unchanged | no: pass gate |
| VIX/VIX3M<0.9 x1.5 | 100K | 71.9 / 3.9 / 15.0 | -16.9 [-52.7, +1.4] | +6.7 [+2.0, +13.3] | +9.0 [+2.9, +17.7] | 0.021 | +8.6 / +0.2 | unchanged | no: pass gate |
| RSI5<30 x0.5, >70 x1.5 | 150K | 63.4 / 12.4 / 22.6 | -5.1 [-13.6, +1.1] | +1.4 [+0.0, +4.2] | +2.0 [+0.5, +4.8] | 0.026 | +3.1 / +0.4 | unchanged | no: pass gate |
| RSI5<30 x0.5, >70 x1.5 | 100K | 71.9 / 3.9 / 15.0 | +0.2 [-0.9, +1.4] | +2.6 [+0.2, +6.0] | +7.3 [+2.3, +14.7] | 0.026 | +6.8 / +0.6 | unchanged | WIN (provisional) |
| NR7 x1.5 | 150K | 63.4 / 12.4 / 22.6 | -4.2 [-14.0, +0.9] | -1.2 [-3.7, +0.0] | +0.8 [-0.9, +2.8] | 0.507 | +1.2 / +0.4 | unchanged | no: pass gate, speed gate, Holm |
| NR7 x1.5 | 100K | 71.9 / 3.9 / 15.0 | +1.4 [-1.2, +3.4] | +0.9 [-0.5, +3.3] | +2.8 [-1.4, +8.8] | 0.362 | +1.0 / +0.8 | unchanged | no: speed gate, Holm |

## Controls and ALL-window check (frontier test)

Uniform sizes at x1.1 round back to 3 micros on 100K and x1.2 to x1.5 all round to 4, so those rows repeat. 150K rows with identical numbers mean the size grid did not change there.

| plan | case | days up / down | judge pass | judge P60 | judge dPass [CI lo] | judge dP60 [CI lo] | ALL dPass [CI lo] | ALL dP60 [CI lo] |
|---|---|---|---|---|---|---|---|---|
| 100K | RSI5<30 x0.5, >70 x1.5 (frozen) | 337 / 165 | 72.1 | 22.3 | +0.2 [-0.9] | +7.3 [+2.3] | -1.2 [-6.4] | +6.7 [+2.5] |
| 100K | RSI5 paper-sign <30 x1.5, >70 x0.5 | 165 / 337 | 66.8 | 9.0 | -5.1 [-12.7] | -6.0 [-13.5] | -6.7 [-10.0] | -5.3 [-10.6] |
| 100K | uniform NOISE x1.1 every day | 1252 / 0 | 71.9 | 15.0 | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] |
| 100K | uniform NOISE x1.2 every day | 1252 / 0 | 49.0 | 24.8 | -22.9 [-54.1] | +9.8 [+3.1] | -21.6 [-38.2] | +12.4 [+4.6] |
| 100K | uniform NOISE x1.25 every day | 1252 / 0 | 49.0 | 24.8 | -22.9 [-53.7] | +9.8 [+3.1] | -21.6 [-37.8] | +12.4 [+4.5] |
| 100K | uniform NOISE x1.5 every day | 1252 / 0 | 49.0 | 24.8 | -22.9 [-54.3] | +9.8 [+3.1] | -21.6 [-38.0] | +12.4 [+4.4] |
| 150K | RSI5<30 x0.5, >70 x1.5 (frozen) | 337 / 165 | 58.3 | 24.7 | -5.1 [-13.6] | +2.0 [+0.5] | -2.8 [-7.6] | +2.3 [+0.6] |
| 150K | RSI5 paper-sign <30 x1.5, >70 x0.5 | 165 / 337 | 46.5 | 14.7 | -16.9 [-30.4] | -7.9 [-18.0] | -9.3 [-18.3] | -5.5 [-11.7] |
| 150K | uniform NOISE x1.1 every day | 1252 / 0 | 63.4 | 22.6 | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] |
| 150K | uniform NOISE x1.2 every day | 1252 / 0 | 63.4 | 22.6 | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] |
| 150K | uniform NOISE x1.25 every day | 1252 / 0 | 63.4 | 22.6 | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] | +0.0 [+0.0] |
| 150K | uniform NOISE x1.5 every day | 1252 / 0 | 52.2 | 25.0 | -11.2 [-18.9] | +2.3 [-5.3] | -6.0 [-11.7] | +3.1 [-1.0] |

## Proxy plans (directional only; $100-stop NOISE stream, built 50K/25K use a $75 stream not in the repo)

| tilt | plan (proxy, directional) | dPass | dP45 | dP60 [CI] |
|---|---|---|---|---|
| inv-vol grow-only (>=1) | 50K | -2.9 | +7.9 | +7.1 [-0.2, +13.2] |
| inv-vol grow-only (>=1) | 25K | -4.5 | +2.3 | -0.8 [-6.5, +3.7] |
| VIX/VIX3M<0.9 x1.5 | 50K | -2.3 | +7.9 | +4.3 [+0.3, +9.3] |
| VIX/VIX3M<0.9 x1.5 | 25K | -11.8 | +4.3 | -0.9 [-11.5, +1.6] |
| RSI5<30 x0.5, >70 x1.5 | 50K | +5.7 | +7.1 | +4.3 [+0.3, +8.7] |
| RSI5<30 x0.5, >70 x1.5 | 25K | -3.1 | +7.0 | +4.8 [-3.6, +8.2] |
| NR7 x1.5 | 50K | -0.2 | +0.5 | +1.2 [-0.8, +2.3] |
| NR7 x1.5 | 25K | -9.1 | +2.0 | +0.0 [-4.0, +1.7] |

## Every config tried (35, pick window)

| family | config | skips/tilt | pick 150K dP60 / dPass | pick 100K dP60 / dPass |
|---|---|---|---|---|
| rsi5 | RSI5<30 x1.5, >70 x0.5 | tilt | -2.9 / +0.0 | -4.9 / -13.1 |
| rsi5 | RSI5<30 x1.5, >70 x1 | tilt | -3.5 / +0.0 | +0.0 / -16.6 |
| rsi5 | RSI5<30 x1, >70 x0.5 | tilt | +0.0 / +0.0 | -4.7 / -3.7 |
| rsi5 | RSI5<35 x1.5, >65 x0.5 | tilt | -4.1 / -0.4 | -4.3 / -13.1 |
| rsi5 | RSI5<25 x1.5, >75 x0.5 | tilt | +0.2 / +0.0 | -2.3 / -13.3 |
| rsi5 | RSI5<30 x2, >70 x0.5 | tilt | -5.7 / -0.4 | -4.7 / -29.8 |
| rsi5 | RSI5<30 x1.25, >70 x0.75 | tilt | +0.0 / +0.0 | -4.9 / -13.1 |
| rsi5 | RSI5<30 x0.5, >70 x1.5 | tilt | +3.1 / +0.4 | +6.8 / +0.6 |
| nr4 | NR4 x1.25 | tilt | +0.0 / +0.0 | +3.9 / -0.2 |
| nr4 | NR4 x1.5 | tilt | +1.6 / +0.4 | +3.9 / -0.2 |
| nr4 | NR4 x2.0 | tilt | +0.6 / +0.8 | +10.1 / -11.9 |
| nr4 | NR4 x0.5 | tilt | +0.0 / +0.0 | -2.3 / -2.7 |
| nr7 | NR7 x1.25 | tilt | +0.0 / +0.0 | +1.0 / +0.8 |
| nr7 | NR7 x1.5 | tilt | +1.2 / +0.4 | +1.0 / +0.8 |
| nr7 | NR7 x2.0 | tilt | -2.5 / +0.8 | +5.1 / -6.0 |
| nr7 | NR7 x0.5 | tilt | +0.0 / +0.0 | -0.4 / -2.7 |
| trendday | prior trend-day x0.75 | tilt | +0.0 / +0.0 | -1.4 / +0.0 |
| trendday | prior trend-day x0.5 | tilt | +0.0 / +0.0 | -1.4 / +0.0 |
| invvol | inv-vol clip(.5,2) | tilt | +3.5 / +0.8 | +10.5 / +6.0 |
| invvol | inv-vol clip(.75,1.5) | tilt | +3.5 / +0.8 | +7.6 / +4.7 |
| invvol | inv-vol shrink-only (<=1) | tilt | +0.0 / +0.0 | -6.4 / +3.5 |
| invvol | inv-vol grow-only (>=1) | tilt | +3.5 / +0.8 | +17.7 / +2.5 |
| dirvol | direct-vol clip(.5,2) | tilt | +0.8 / +0.0 | -3.5 / -24.0 |
| dirvol | direct-vol shrink-only | tilt | +0.0 / +0.0 | -4.9 / -7.8 |
| dirvol | direct-vol grow-only | tilt | +0.8 / +0.0 | +1.2 / -16.2 |
| vix3m | VIX/VIX3M>1 x0.75 | tilt | +0.0 / +0.0 | +0.2 / +0.4 |
| vix3m | VIX/VIX3M>1 x0.5 | tilt | +0.0 / +0.0 | +0.2 / +0.4 |
| vix3m | VIX/VIX3M<0.9 x1.5 | tilt | +1.4 / +1.8 | +8.6 / +0.2 |
| vix3m | VIX/VIX3M>1 x0.5, <0.9 x1.5 | tilt | +1.4 / +1.8 | +8.6 / +0.6 |
| opex | 3rd-Friday opex x0.5 | tilt | +0.0 / +0.0 | +1.0 / -0.8 |
| opex | 3rd-Friday opex x0.75 | tilt | +0.0 / +0.0 | +1.0 / -0.8 |
| opex | 3rd-Friday opex x1.5 | tilt | -1.4 / +0.2 | +0.6 / -0.6 |
| rsi5_skip | skip NOISE RSI5>80 | skip (dropped by pick win-rate gate) | - | - |
| trendday_skip | skip NOISE after prior trend-day | skip | -6.0 / +1.8 | -3.5 / +1.4 |
| opex_skip | skip NOISE on 3rd-Friday opex | skip (dropped by pick win-rate gate) | - | - |
