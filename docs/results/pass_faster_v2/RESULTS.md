# pass_faster_v2 (research only, 2026-12-03). Full tables: tables.md; raw: results.json; scripts: prep.py, run_v2.py, report.py, calib.py (+ path-patched copies sim150_local.py, final_local.py)

## Method / calibration
The MNQ minute bars (days.pkl) are gone, so prep.py rebuilds the sim inputs from repo streams: 1266 trading days (union of stream dates), price level per day from CANDACE entries,
NOISE $100-stop stream (pass_faster_100), CANDACE 310 trades (pass_faster_c125). Same simulator as final_search (sim150.py + brake150/final patches; C40, day stop 38 %, DLL, EOD MLL, 1 position).
CALIBRATION: built rows reproduce EXACTLY: 150K 76.4 % / 82 d (profit $100,575), 100K 71.4 % / 87 d ($60,345); n=1252 starts. Gap = 0.
25K/50K built rows need a $75-stop NOISE stream that is not in the repo: they are run with the $100 stream (PROXY: 25K 53.3 %, 50K 54.8 % vs 61.8/66.3 built). Their levers are directional only, own-base comparison.
Metric "p45/p60" = share of ALL starts that pass within 45/60 trading days. Eras: ALL (starts 2021-10..2026-10) / JUDGE (starts 2024+; decides).
Win rate per trade (streams): NOISE $100 stop 43.4 % (740 trades), CANDACE 39.7 % (310). Sizing/brake levers do not change it; day lock only skips later trades of a day.

## Built rows (pass / p45 / p60 / median, ALL | JUDGE)
- 150K 76.4/13.0/25.9/82 | 58.0/11.3/20.7/71   - 100K 71.4/5.2/14.9/87 | 65.8/3.5/13.8/88
- 50K proxy 54.8/20.0/31.9/53 | 46.7/14.6/24.8/59   - 25K proxy 53.3/27.5/38.2/45 | 49.5/21.7/31.5/48

## Levers vs built row (pass >= built in both eras AND p60 higher in both eras)
| lever | 150K | 100K | 50K (proxy) | 25K (proxy) |
|---|---|---|---|---|
| 4 day lock 0.3-0.9 (NOISE, or +CANDACE) | no change (+/-0.1) | no change | 0.3: pass +0.9/+1.5, p60 +0.8/+0.7 (small) | 0.3-0.8: pass +0.5/+0.6, p60 +0.7..1.5 both eras, median -1 |
| 4 CANDACE cushion grow | no: pass -3..-7, p60 +1..+1.5 | no: pass -10..-14 | no: pass or p60 gain not both eras | no: pass -5..-8 |
| 4 band shift x0.75/x1.25 | no: pass -3..-7 | no: pass -8..-15 | x0.75: J pass +3.9, p60 +0.4/+1.0, ALL pass -0.7: marginal | pass flat, p60 flat |
| 4 NOISE +1 | identical (plan cap) | no: pass 50.8/44.8 | no: pass 48.2/40.7 | no: pass 35.5 |
| 4 CANDACE +1 micro | pass 75.6/58.0 (-0.8 ALL), p60 +0.5/+1.1: not strictly | no: pass 65.8 < 70 | no | no |
| Quinn 4 taper to 1 micro near target | no: p60 halves (12.4/10.8) | no: p60 9.6/8.1 | no | flat |
| Quinn 1 profit lock 0.5x cap | = day lock row: nothing on 100K/150K; tiny gain 25K/50K | | | |
| 1 stagger 2-5 accounts, 10-20 d apart | p60 28.4 -> 28.4-30 ALL, J 24.1 | 14.9 -> 16.4, J 18.3 | +3.8 ALL, +3.8 J | +5.8 ALL, +7.2 J |
| 2 reset policy | immediate restart is already the base chain: first pass median 101 d, 1.04 evals ($264); no wait/time-stop helps (waits only add days) | 111 d, 1.25 evals ($237) | 86 d, 1.72 ($206) | 76 d, 1.74 ($202) |

Stagger/portfolios: same-day accounts are perfectly correlated (same signals) = no speed, only cost. Staggering gives only a small p60 gain (it adds second chances inside 60 d) at N x eval fees
(25K 3 accounts: +5.8 pts p60 for ~$604 vs $202; fees 50K-150K UNVERIFIED). 100K/150K: +1.5/+0 pts for 3x cost: not worth it.
3 plan choice (first pass within 60 d, built rows): 25K 38.2 % and 50K 31.9 % (proxy) beat 150K 25.9 % and 100K 14.9 % but pass 53-55 % is below the 70 % floor (unreachable: pass70/passfloor). Among rows with pass >= 70 %: 150K (25.9 % within 60 d, $264 per first pass) beats 100K (14.9 %).

## Conditional on Lucid dropping the EVAL consistency rule (UNVERIFIED; repo says Pro eval 40 % CONFIRMED D187 - needs Lucid check; day stop also off)
| plan | pass ALL/J | p45 ALL/J | p60 ALL/J | median ALL/J | vs built |
|---|---|---|---|---|---|
| 150K consoff | 78.0/61.0 | 15.6/15.9 | 29.9/27.5 | 78/64.5 | beats built: pass +1.6/+3, p60 +4/+6.8 |
| 100K consoff | 72.9/68.5 | 6.5/6.0 | 18.5/20.1 | 83/76 | beats built: pass +1.5/+2.7, p60 +3.6/+6.3 |
| 50K consoff (proxy) | 59.7/55.5 | 23.5/20.7 | 36.2/32.1 | 51/53 | pass +4.9/+8.8, p60 +4.3/+7.3 |
| 25K consoff (proxy) | 60.0/61.4 | 36.7/36.7 | 47.0/46.2 | 41/41 | pass +6.7/+11.9, p60 +8.8/+14.7 |
| 25K DLL off (consistency on) | 53.3/49.5 | identical to DLL on (DLL never binds with these sizes) | | |
| 25K DLL off + consoff | 60.0/61.4 | identical to consoff DLL on | | |
Day lock under no-consistency: +0.0-0.5 pass, +0.4..1.2 p60 (25K), nothing elsewhere. Bigger size without consistency (N+1 / nc+1) lifts p60 to 31-50 % but pass drops under 70 on 100K (55-67 %) = rejected.

## Verdict
No built-code-compatible lever raises P(pass <= 60 d) on 100K/150K while keeping pass >= built and >= 70 %: the built rows are at the efficient frontier of size vs pass (extra size lifts p60 but cuts pass). 
Tiny wins on 25K/50K (day lock 0.3-0.5, proxy data) and staggering (cost x N). Only the unverified "no eval consistency" regime moves 150K/100K meaningfully (p60 +4/+6.8 and +3.6/+6.3 held-out, pass up).
