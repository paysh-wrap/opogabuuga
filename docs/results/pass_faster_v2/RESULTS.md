# pass_faster_v2 - status: BLOCKED, no new numbers (research only, 2026-12-03)

## What happened
The simulator (pass_fastest/sim150.py, final_search/final.py) loads the MNQ 1-minute day bars from
`/tmp/claude-0/-home-user-opogabuuga/a242e4b9-.../scratchpad/data/days.pkl`. That scratch dir no longer exists and the file is not in the repo
(find / -name days.pkl: nothing). The only bars in the repo are a small candace_london_asia/bars_mnq_1m.csv. So the built rows
(D162/D163) cannot even be reproduced, and no lever below was measured. I report no invented figures.

## What is ready
`levers.py` (same folder, NOT RUN) drives levers 1-3 from the sim's per-start arrays (out, ses) of the 5y rolling run:
- staggered N-account portfolios (2x1, 2x5, 3x5, 5x5, 5x10, 5x20 days apart): calendar days to FIRST pass + evals bought
- reset policy: immediate / wait 5-10-20 d / time-stop T 30-90 sessions: median, p75, evals per pass, $ (fees 25K $116 verified; 50K/100K/150K $120/$190/$255 UNVERIFIED)
- ALL and JUDGE (2024-26) windows reported separately.
Run from backend/ with PYTHONPATH=. once days.pkl is regenerated (gen via session20/noise3 on the Databento MNQ minute data).
Note same-day parallel accounts are perfectly correlated (same signals): no speed gain, only cost; only staggering can matter.

## What the existing results already say (no new sim)
- 150K CANDACE grow and 50K day lock 0.4 from final_search are already built (D163). 25K and 100K: final_search found no row beating the built one under the strict rules.
- Pass floors: built 150K 76.4 %, 100K 71.4 % (>= 70 %, any lever must keep >= 70 %); 50K 66.3 %, 25K 61.8 % (must not drop).
- Per-trade win rate: never measured in these sims, only pass/median. A win-rate column needs the per-trade streams (streams_*.csv) and is open.

## Levers vs built row (held-out): none proven
| lever | beats speed AND pass % held-out? |
|---|---|
| 1 portfolio stagger | not measured (script ready) |
| 2 reset/repurchase policy | not measured (script ready) |
| 3 plan choice per $ | not measured; fees for 50K-150K unverified |
| 4 new brakes/locks | final_search already exhausted: nothing new beats built on both |
| 5 MGC add-on / late-day | not measured; MGC data is 30-day Yahoo = UNVERIFIED, late-day PF 1.12 UNVERIFIED |
| Quinn 1-4 (profit-lock 0.5x, cushion sizing, event-day skip, target taper) | not measured; lock/taper variants overlap with built day lock / near-target taper already tried in final_search (no win) |
