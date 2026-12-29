# Statistician review: Asia/London + YouTube backtests (UNVERIFIED data, no app change)

Scope: `jHEXI Asia gold ORB` as coded in `yt_bt.py::asia_orb` (MGC via GC=F 1h, range = the 18:00 hourly bar, entry on 1h close outside, stop = midpoint, flat 01:00, Mon-Thu sessions, $3.60 RT). I re-ran it from the scripts. The recomputed trades match yt_results.csv (458 trades, PF 1.23 at 2R, +$5,253).

## 1. Is PF 1.2 distinguishable from zero edge?
Not at conventional levels.
- Mean per trade at 2R: +$11.47, SD $166, so SE $7.78 and t = 1.47. 95% CI is -$3.8 to +$26.7. A 10-trade block bootstrap gives -$3.1 to +$36.1.
- Bootstrap PF (5,000 resamples): 95% CI 0.93 to 1.60. P(PF <= 1) is about 7% (1.5R: 9%, 2.2R: 8%).
- Mean R is about 0 (+0.007R, CI -0.11 to +0.13). The dollar edge exists only on wide-range, high-risk days, which points to a volatility-regime effect, not a clean rule edge.
- Permutation vs random direction, same entry bar and same stop distance (500 draws): null mean is -$0.98 per trade (about PF 0.99). One-sided p = 0.044 for both mean and PF. That is a single pre-chosen test, which this was not.
- Concentration: Jan-Jun 2026 (90 trades) made +$5.9k. The other 368 trades made -$618 (PF 0.96). Dropping the top 10 trades gives -$1,418. Month-level P&L is dominated by Jan-Feb 2026, the gold spike. The "OOS 1.35 vs IS 1.07" is that one episode, because the cut (2026-02-03) puts Feb 2026 in OOS.
- Costs are not the main issue: gross PF is 1.31, with 2x costs 1.15 and 3x costs 1.08. Noise and regime are the issue.

## 2. Multiple testing
Logged configurations: about 50 rows in table.md, about 60 5m-sanity rows, and 38 in yt_results.csv, so about 150 variants. They are heavily correlated, so about 20 distinct ideas. Add the selection of videos and the choice of rr, range and exit, none of which were pre-specified. jHEXI was the only survivor of about 8 MGC candidates in RESULTS.md.
- Bonferroni over 20 independent ideas: 0.044 x 20 = 0.88. Over 50: capped at 1. Needed single-test p is about 0.001 to 0.0025 (t above about 3).
- White/Hansen-style reasoning: the best of about 20 noisy strategies with t about 1.5 is the expected maximum under pure noise. The expected max t of 20 null draws is about 1.9. The observed t is below it.
- The three rr variants (1.5/2.0/2.2) are one trial, not three confirmations.

## 3. Biases
- 1h proxy: range is the whole 18:00 hour, not 30m, and entry is on the 19:00 close. Stops are wider (average risk about $121 per trade) and the entry is later. The 5m 30m-range version has only 39 trades (PF 1.44, CI uninformative). The proxy is not the rule in the video.
- Stop-before-target intrabar is conservative for wins. It is not conservative for stops filled at the midpoint in thin overnight liquidity: no slippage model beyond 1 tick.
- Unrolled gaps: the median 18:00 reopen gap is 0.7 pt against a median 18:00 bar range of 9.7 pt, so the effect is small. Roll days (about every 2 months) are not handled and could create false breaks or P&L jumps. Not quantified.
- Yahoo GC=F is full-size gold, not MGC. Hourly bars are thin and unaudited.
- Survivorship: the video was chosen because it claimed success (PF 7.29 on 30 days). Its own 365-day PF is 1.30, and the author says the rule is re-optimised weekly and fails for months. The 1.2 here is consistent with regression to a small or null edge.
- 2.4 years is one gold regime.

## 4. Sample and test design required before the app may use it
Power: to detect the observed +$11.5 per trade (SD $166) at 80% power needs about 1,640 trades, about 8.6 years at 190 trades per year. With winner's-curse shrinkage to about $6, it needs about 6,000 trades (32 years), which is impossible. So only a real edge of about $12 or more can be confirmed, and Databento 2019-2026 gives about 1,350 trades (power about 70%).
Required protocol:
1. Freeze one rule before touching data: 30m range from 5m or 1m, 5m close outside, midpoint stop, 2R only, flat 01:00, Mon-Thu, stop slippage 2 ticks, costs of at least $3.60.
2. Data: Databento MGC.v.0 1m, 2019-2026, per the project rule (pick on 2019-2023, judge on 2024-2026). No parameter search on the judge set.
3. Pass criteria, all required:
   - OOS block-bootstrap 95% lower bound for mean $ per trade > 0 at 2x costs
   - permutation p < 0.01
   - deflated against all variants tried
   - PF > 1.1 with the best quarter removed
   - positive in at least 5 of 7 calendar years
4. Then at least 12 months of forward paper trading (about 190 trades) in SHADOW, as a sanity check only.

## Verdict
1. Not distinguishable from zero edge: t = 1.47, PF CI 0.93-1.60, mean CI crosses 0.
2. After about 20 distinct ideas tried, deflated p is about 0.9. It is expected data-snooping noise.
3. Almost all profit is Jan-Jun 2026 (gold spike). The other 368 trades have PF 0.96.
4. The 1h proxy is not the video's rule, and the 30m/5m version has too few trades (39) to say anything.
5. Do not use it in the app or in sizing. Run the frozen test above on Databento MGC.v.0 before reconsidering.
