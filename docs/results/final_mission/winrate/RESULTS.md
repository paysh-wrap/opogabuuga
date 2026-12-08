# Win-rate / eval-pass research (held-out), 2026-12-08. Research only; no app code or config touched.

## Plain-English summary
- Nothing qualifies to SHIP. Only a thin slice of the studies could be run, and nothing that was run beat the held-out rule.
- The full simulator cannot be re-run offline. Its 1-minute bar cache (days.pkl, a scratchpad file) is gone, Databento is locked, and only about one month of MNQ 1m bars is committed (candace_london_asia/bars_mnq_1m.csv). So W2 (re-simulated pass rates), W3 (filters re-test) and W5 (exits) are NOT run. I did not invent numbers.
- What could be run: W4 weekday / grade / gap / entry-hour skips, using the committed per-trade streams. CANDACE: 310 MNQ trades, 2021-10..2026-10, pick 2021-23 (160 trades) vs judge 2024-26 (150). Main S19 daily NOISE+FADE: 1,535 trades, 2019-05..2026-11, pick to 2023 vs judge 2024-26. Script w4_dow.py, output w4_output.txt.
- Multiple comparisons: 12 skip variants per stream. For CANDACE the best pick-period uplift (skip Tuesday, +81.5 pts) has a permutation p of 0.56. That is what pure noise gives, and it reversed in the judge years.

## Per-study verdicts
- W2 pass rate per plan: NOT RE-RUN (bar cache gone). Existing figures only, from pass_fastest/final_search/RESULTS.md, a sim with a 2021-23 pick and 2024-26 judge. Built rows, all-era pass / median days / judge pass: 150K 76.4% / 82 d / 58.0%; 100K 71.4% / 87 d / 65.8%; 50K 66.3% / 62 d / 56.5%; 25K 61.8% / 56.5 d / 54.6%. eval_odds.yaml regular rows are lower (25K 52%, judge 37%). Judge-year pass is 10-20 points below the all-era figure on every plan, so the headline pass rates are optimistic. DON'T SHIP anything new; the existing study already rejected every faster row.
- W3 filters (trend vwap / ema200_5m / utbot_5m, MSO) on NOISE+CANDACE: NOT RUN. These need bars, which are missing. The study to run once MNQ.v.0 1m data is back: pick on 2019-23, judge 2024-26, test each filter alone (3 variants), fixed a priori. Report win rate, PF and drawdown, and use a Bonferroni threshold of 0.05/3. DON'T SHIP (no evidence).
- W4 regime skips (partial):
  - CANDACE weekday: skip-Tuesday pick +81.5 pts, judge -117.8 pts (n 29 / 34). Reversed. Skip-Friday pick -12, judge +305. Neither is stable. DON'T SHIP.
  - CANDACE gap flag: skipping gap trades loses in both periods (-109.5 pick, -87.8 judge). Skipping the 10:00 hour: +22.5 pick, +45.8 judge on only 8 and 7 trades, p not significant, too small a sample. DON'T SHIP.
  - Main S19 NOISE+FADE: every weekday, hour and strategy skip cuts profit in both periods. The one exception is skipping the 14:00 hour (judge +19.6, pick -2,092), which is noise. This matches the D153 rejection of the gap-day skip. DON'T SHIP.
  - Not run: news proximity, ATR-percentile and NOISE gap-day skips (no volatility or news fields in the streams; D153 already rejected the gap-day skip).
- W5 exit management (BE timing, partials, trailing): NOT RUN, because it needs bar paths. The committed NOISE streams carry no MFE/path data. CANDACE has pA/pB/p1/pts1m columns, but I did not mine them. A single tested variant would need the 1m bars. DON'T SHIP (no evidence).

## Baselines (held-out, gross points, from the streams)
- CANDACE MNQ pts: pick win 41.2%, PF 1.37, max DD 204 pts; judge win 38.0%, PF 1.26, max DD 222 pts, +557 pts on 150 trades. Win rate fell about 3 points out of sample.
- Main S19 daily $: pick 50.4% days positive, PF 1.27, max DD $2,427; judge 57.0%, PF 1.52, max DD $2,079 (n 956 vs 579). Mondays are already off in this stream, and the S19 config was itself tuned on the full period, so even the judge years are not clean.

## Honesty notes
- The pass-rate and win-rate numbers above come from a stream already selected by earlier sessions. I treat the judge years as mildly optimistic.
- A real search would need bars. The gap is data, not method.
