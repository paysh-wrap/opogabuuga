# STATISTICIAN: audit of the fast-pass evidence + acceptance test (research only, 2026-12-03)

Target per user (latest): pass within 45-60 TRADING days, overall pass >= 70 %. Trade win rate is not a constraint.
No app code changed, nothing committed. Scripts: `stat_scripts/` (boot.py -> ci.py, paired.py; run from backend/ with PYTHONPATH=.; they reuse the analysts' `final_local.py` sim, which reproduces built 150K 76.4 % / 82 d and 100K 71.4 % / 87 d exactly).

## 1. Audit of the pass70 / final_search claim

**Search size.** The pass70 store holds 60,385 distinct configs (150K 39,315 | 100K 14,903 | 50K 4,537 | 25K 1,630), plus passfloor/within60/final_search/smaller_plans/beat109 rows (~1.1K new). The built 150K and 100K rows were picked from ~39K and ~15K configs respectively. Configs share the same trade streams, so the effective number of independent hypotheses is lower, but not small: sizing, brakes and locks move outcomes a lot.

**Held-out or in-sample?** In-sample. Every search used ALL (2021-10..2026-10) as the objective and used JUDGE (2024-26) and PICK (2021-23) as FILTERS (judge >= built-3, pick >= built-5). A window used as a filter in a search of tens of thousands of configs is not held-out. JUDGE is also a sub-window of ALL. No clean hold-out exists today.

**Censoring and the median.** "Pass %" counts still-open accounts as non-passes. Built 150K: 21 % of ALL starts and 37 % of JUDGE starts are still open at data end. Median days is computed among passers only, so it falls whenever a change loses slow passers; comparing medians across configs with different pass % is invalid. Use P(pass <= H days) over ALL starts instead.

**Uncertainty (my moving-block bootstrap on the per-start outcomes, 2,000-3,000 resamples, block 120 starts = 6 months; 60 and 250 give the same picture).** Consecutive daily starts overlap almost entirely, so the 1,252 starts are worth roughly 10-20 independent draws, not 1,252.

| built row | metric | ALL point [95% CI] | JUDGE 2024-26 point [95% CI] |
|---|---|---|---|
| 150K | pass | 76.4 [60.7, 94.4]; P(>=70)=0.85 | 58.0 raw [38, 81]; P(>=70)=0.17 |
| 150K | pass, starts with >=250 d follow-up | 87.9 [77.6, 100] | 73.4 [53.8, 95.2] |
| 150K | P(pass<=60 d) | 25.9 [12.5, 44.3] | 20.7 [6.8, 42.8] |
| 150K | P(pass<=45 d) | 13.0 [5.8, 22.5] | 11.3 [4.1, 23.7] |
| 150K | median days (passers) | 82 [59, 204] | 71 [54, 298] |
| 100K | pass | 71.4 [54.9, 93.0]; P(>=70)=0.69 | 65.8 [41, 93]; P(>=70)=0.47 |
| 100K | P(pass<=60 d) | 14.9 [5.9, 26.9] | 13.8 [3.4, 29.9] |
| 100K | P(pass<=45 d) | 5.2 [0.6, 11.9] | 3.5 [0.6, 8.9] |
| 100K | median days | 87 [71, 121] | 88 [67, 136] |

25K / 50K built rows (stored, point only): pass 61.8 / 66.3 (both below 70 by design: floor was lowered to 62 %), P(<=60 d) 33.7 / 32.2 ALL, 23.5 / 24.5 JUDGE. CIs are about the same width as 150K (+-12-15 pts on P(<=60)). The analysts' 25K/50K v2 rows use a $100-stop proxy (pass 53-55 %), not the built $75 rows.

**Is the 70 % floor met with confidence? No.** The lower 95 % bound is 55-63 % for both plans. As a point estimate on the in-sample 5 years: 150K clears it (76.4), 100K barely (71.4, margin 1.4 pts, a coin flip: P(>=70) about 0.7). In the most recent window both are below 70 on the raw measure, and the 150K judge value is mostly censoring (37 % open). With five years of data, a CI-lower-bound-at-70 test is unattainable for any config whose true pass is below roughly 90 %; the test below therefore uses P(pass>=70) and paired comparison.

**Deflation of the speed claim.** Out-of-time test on the pass70 store: take configs with PICK pass >= 70, pick the top 1 % by PICK P(<=60 d), look at JUDGE. 150K: PICK P(<=60) 46.3 -> JUDGE 12.3, while the average feasible config goes 25.5 -> 15.1. 100K: 43.1 -> 12.6 vs 26.9 -> 12.7. The winners kept none of their edge (below the mean). Pass ranks barely transfer PICK -> JUDGE (rank correlation of pass: 0.17 on 150K, 0.27 on 100K, 0.40 on 50K); P(<=60) ranks transfer better (0.71 / 0.86 / 0.34) because they mostly reflect size. Caveat: JUDGE is a different regime and partly censored, so some of this is regime, not selection. Net: the coarse gain (bigger size, e.g. 150K median 159 -> ~85, 100K 152 -> ~87) is real in direction; the fine tuning (D161-D163 steps of 1-8 days, 2 pts of pass) is indistinguishable from zero and should not be claimed.

## 2. Is 45-60 trading days at >= 70 % pass attainable? (within60 + pass70 + v2 evidence)

No, on any plan. Frontier = best P(pass<=60 d) among stored configs with ALL pass >= 70:

| plan | best P(<=60) at pass>=70 (ALL) | its JUDGE P(<=60) | built row P(<=60) / P(<=45) | what 60 d costs |
|---|---|---|---|---|
| 25K | none reaches 70 (max pass 63.5-65.7) | - | 33.7 / n.a. | median 56 d at 61.8 % pass |
| 50K | 21.6 (pass 73.0, median 80) | 20.3 | 32.2 at 66.3 % pass | median 62 d at 66.3 % |
| 100K | 26.0 (pass 71.2, median 90) but JUDGE pass 49 | 16.9 | 14.9 / 5.2 | - |
| 150K | 27.2 (pass 70.6, median 77) | 22.7 | 25.9 / 13.0 | median ~60 d only at ~63 % pass |

- At >= 70 % pass, P(pass within 60 d) is about 15-27 % and P(within 45 d) is 5-13 %; the median passer needs 77-90 d. The upper CI bound of P(<=60) for the best built row (150K) is 44 %, still below one half.
- A typical (50 %) start passing within 60 d needs about P(<=60) >= 50 %. In all stores that level appears only with pass of roughly 50-58 % (v2 proxy rows consoff + N+1: P(<=60) 49-50 %, pass 49-58 %), i.e. well below 70.
- Speed comes from size, size costs pass (150K: N5 75.8, N6 70.3, N7 67.1, N8 61.7), so the achievable set is a frontier, not a point. Nothing in the evidence moves the frontier by more than a couple of points.
- If Lucid has NO eval consistency rule (official page per v2 RESEARCH.md; conflicts with D138/D158), the "consoff" regime lifts 150K to pass 78.0 / P(<=60) 29.9 (JUDGE 61.0 / 27.5); still nowhere near 45-60 d at 70 %. Verify the rule before relying on it; test any lever under C40 (the conservative regime).
- Staggering or resetting accounts changes the metric (first pass among several accounts, at N x the fee) and same-day accounts are perfectly correlated; report cost per pass, do not count it as faster passing of one eval.

## 3. ACCEPTANCE TEST for any new lever (all items required)

1. **Metrics.** Primary: P(pass <= 60 d) and P(pass <= 45 d) over ALL starts (denominator = all starts, never conditional on passing; use starts with >= 60 d of data left for these). Constraint metric: pass %, reported both raw and on starts with >= 250 d follow-up. Median days is secondary and never a basis for acceptance.
2. **Data split.** Freeze the lever, grid and decision rule in writing before running. Select only on starts 2021-10..2023-12. The 2024-01..2026-10 window is BURNED for the existing families (used as a filter in every earlier search); results there count only as a consistency check, not as proof. Real confirmation needs data the search never saw: new bars from 2026-11 on, or a >= 60-session PAPER/replay run; until then label any acceptance "provisional".
3. **Starts and bootstrap.** Every trading-day start (about 1,250), same sim, built row recomputed in the same run. Moving block bootstrap, block 120 starts (also 60 and 250 as sensitivity), >= 5,000 resamples, SAME resampled indices for lever and built row (paired). Report percentile 95 % CIs.
4. **Pass-rate gate.** In both the selection window and the judge window: point pass >= 75 % (a 5-pt margin, since the CI cannot be made to clear 70), P_boot(pass >= 70) >= 0.80, and paired difference vs built with CI lower bound >= -2 pts (non-inferiority).
5. **Speed gate.** Paired difference in P(<=60 d) (and in P(<=45 d)) must have a 95 % CI lower bound > 0 in the selection window, a positive point estimate in the judge window, and a point gain >= +3 pts (about +12 % relative on 150K), after the multiplicity correction in 6. A lever must also sit ABOVE the existing pass vs P(<=60) frontier (higher P(<=60) at equal pass), not on it: size-ups and looser brakes just move along the frontier and are rejected.
6. **Multiple testing.** Log every config evaluated for that lever family (count K, including grid points and variants "tried once"). Use the max-statistic (reality-check) bootstrap over the full family, or Holm on paired bootstrap p-values; the adjusted p must be < 0.05. If K is not logged, the result is exploratory and cannot be accepted. Rule of thumb: for K >= 50 variants, expect the best to look 1-2 pts better by chance alone, so effects under about +3 pts of P(<=60) cannot be told from noise.
7. **Consistency / rule check.** On every passing simulated eval: largest day <= 40 % of profit at the pass check (C40; day stop 38 %), min profitable days met, no MLL/DLL breach, no hold-rule or hedge violation; report the number of passes where the consistency day stop was binding and the share of passes won by a single day. Run under C40; a lever that only works with consistency off is "regime-dependent" and needs Lucid confirmation first. Also report the funded-stage payout consistency (40 % / 35 %) impact if the lever creates large single days.
8. **Reproducibility.** Built row must reproduce exactly (150K 76.4 / 82 d, 100K 71.4 / 87 d, 50K 66.3 / 62 d, 25K 61.8 / 56.5 d) before any number is trusted; proxy streams (the analysts' 25K/50K $100-stop) are not accepted for the built plans.

## 4. Applying it to the analysts' files (present at time of writing)

Found: `pass_faster_v2/tables.md` and `results.json` (94 variants, 4 plans, ~25 levers). `sizing_search/` has only simlib.py and streams (no RESULTS.md yet); `RESULTS.md` in v2 is still the earlier "BLOCKED" note.
- Their own screen ("beats BASE on P(<=60) in both eras with pass >= base") returns nothing for 100K and 150K, and only day-lock 0.3-0.9 variants for the 25K / 50K proxies.
- Paired block bootstrap of dlock 0.3 vs base, my run: 25K proxy ALL dPass +0.6, dP(<=60) +1.6 [0.4, 3.4]; JUDGE +1.6 [0.0, 4.7]. 50K proxy ALL dP(<=60) +0.8 [0.0, 2.1]; JUDGE +0.8 [0.0, 2.3]. Fails gate 5 (below +3 pts, JUDGE CI touches 0, ~94 variants unadjusted, 25K cannot reach 70 % pass anyway). REJECT / not distinguishable from noise.
- Every lever that raised P(<=60) materially (N+1, cgrow, consoff + N+1) did it by cutting pass (100K N+1: P(<=60) 26.8, pass 50.8). That is movement along the frontier: REJECT under the 70 % constraint.
- Not yet testable: sizing_search winners (no results file), reset/stagger policy (different metric; cost per pass not a speed gain).

## Bottom line
The pass70 rows are a reasonable point-estimate improvement in size/speed on 5 in-sample years, but the 70 % floor is not shown with confidence (lower CI ~55-63 %, 100K is a coin flip), the held-out window was used as a filter, and fine-tuned speed gains do not survive deflation. Passing a 70 %-pass eval in 45-60 trading days is not supported by any evidence on file: realistic figures are P(<=60 d) 15-27 % and P(<=45 d) 5-13 %.
