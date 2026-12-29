# Prompt for a new cloud session on the "github" environment (it holds the Databento key)

Repo paysh-wrap/opogabuuga, branch ccr-b8332166-7u3hki. Paste everything below the line.

---
Research-only backtest for the Paytience repo (a live trading app: change NO app code, config or tests; write only under
docs/results/mgc_100k_addon/). Read CLAUDE.md first (binding: Decimal money, MGC must be Databento MGC.v.0, never
MGC.c.0; pick on 2019-2023, judge on 2024-2026).

QUESTION: on a Lucid Pro 100K EVALUATION with the fast pass ON (config/rules/lucid_pro_100k.yaml `fast_pass_100k_cfg`:
NOISE 3 micros @ $100 stop, 2 below $1,000 cushion; CANDACE 3, 2 below $600 cushion; day lock 0.5; EOD drawdown, DLL ON,
40% consistency, 38% day stop), what changes when the MGC add-on is also ON (D184 in docs/DECISIONS.md: MGC NOISE 1 +
MGC CANDACE 1 micro, fixed, same account, max 1 MGC position, account-level DLL / MLL room / kill switch cover both;
100K has no `with_mgc` row so MNQ keeps its own sizes; `mgc_noise_candace_cfg` in the Pro yamls)? Late-day OFF in both.

DATA: Databento GLBX.MDP3 ohlcv-1m, MNQ.v.0 and MGC.v.0, 2019-05 to 2026-11. The key for hist.databento.com is injected
by this environment's network proxy: set DATABENTO_API_KEY to a dummy of the right shape ("db-" + 29 x's); never print or
store a real key. Pattern: docs/results/tools/dbchunks.py. Keep the CSVs out of git.

METHOD: build NOISE and CANDACE trade streams for both markets with the app's own pure engines (backend/app/engine/noise.py,
backend/app/engine/candace_ict.py; MGC settings from `mgc_noise_candace_cfg`), like earlier research
(docs/results/pass_fastest/{sim150.py,within60/lib.py,final_search/final.py}, docs/results/yf30/scripts/lib.py). First
reproduce the built MNQ-only 100K row (pass_fastest/final_search/RESULTS.md: pass 71.4 %, median 87 days, $60.3K) within
a few points, or report the gap. Then run the same eval simulation (every start date, fees, EOD MLL, DLL, consistency, day
stop, one MNQ + one MGC position allowed, account-level stops flatten both) for A = MNQ only and B = MNQ + MGC add-on.

REPORT docs/results/mgc_100k_addon/RESULTS.md: A vs B over all / 2019-23 / 2024-26: pass %, bust %, median days to pass,
simulated profit; MGC stand-alone stats per period (trades, win %, PF, $/trade per micro); plain verdict (helps, hurts, or
no measurable change on held-out 2024-26). Simulated results only: say so. Include scripts. Commit, push to a branch named
research/mgc-100k-test, reply with the table and commit id. No pull request.
