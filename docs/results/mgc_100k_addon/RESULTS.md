# MGC add-on on Lucid Pro 100K fast pass (SIMULATED)

## Main test: old Databento streams (2021-10 to 2026-10)
Databento is locked, so this reuses the trade streams already committed from earlier Databento runs (MNQ.v.0, MGC.v.0, 1-minute)
and the exact pass_fastest simulator (sim150 + brake150 bands + final_search patches; every start day, fees, EOD MLL + lock, DLL $1,800 +
LucidScale, 40 % consistency, 38 % day stop, kill switch + room check, D57 shrink). Script: `scripts/db_addon.py`, output `db_results.json`.
The lost days.pkl (trading-day list + bar opens) was rebuilt from the NYSE calendar and the CANDACE entry prices.

**Gap vs the request:** no Databento MGC CANDACE stream exists, so B = MNQ fast pass + **MGC NOISE 1 micro only** (session15 `N5_MGC.csv`,
$250 stop = `mgc_noise_candace_cfg.noise`). MGC CANDACE cannot be tested without new data. Pick = 2021-10..2023 (data starts 2021-10, not 2019).

Reproduction of the built row (final_search/RESULTS.md 71.4 % / 87 d / judge 65.8 / pick 68.9 / $60.3K): **71.5 % / 88 d / 66.0 / 68.8 / $60.3K** (matches).

| | window | pass % | bust/stuck % | still running % | median days to pass | 5-yr static profit |
|---|---|---|---|---|---|---|
| A MNQ only | all | 71.5 | 20.0 | 8.6 | 88 | $60,345 |
| A | 2021-23 | 68.8 | 3.1 | 28.1 | 79 | |
| A | 2024-26 (held out) | 66.0 | 18.8 | 15.2 | 90 | |
| B + MGC NOISE 1 | all | 61.5 | 29.6 | 8.9 | 81 | $63,405 |
| B | 2021-23 | 67.5 | 14.2 | 18.3 | 81.5 | |
| B | 2024-26 (held out) | **49.2** | **35.0** | 15.8 | 73 | |

MGC NOISE stand-alone, 1 micro, $ incl. costs:

| period | trades | win % | PF | net $ | $/trade |
|---|---|---|---|---|---|
| all | 805 | 39.8 | 1.10 | +2,881 | +3.58 |
| 2021-23 | 369 | 41.2 | 0.93 | -533 | -1.45 |
| 2024-26 | 436 | 38.5 | 1.17 | +3,414 | +7.83 |

**Verdict: HURTS.** On held-out 2024-26 the add-on cuts the pass rate from 66.0 % to 49.2 % and nearly doubles busts (18.8 % to 35.0 %),
even though MGC NOISE made money in that period. The extra $250-risk position shares the same $3,000 drawdown and $1,800 DLL, so losing
streaks on both markets stack. Faster median passes (73 vs 90 d) come only from the accounts that survive. It also fails the pick period
(MGC NOISE PF 0.93 on 2021-23). Do not turn the MGC add-on on for the 100K fast pass. MGC CANDACE is untested (no data).

---
## Earlier side test: 30-day Yahoo data (SIMULATED, UNVERIFIED)

**This is NOT the requested test.** Databento is locked (HTTP 403 `auth_account_locked`) and no old MNQ.v.0 / MGC.v.0 data survives,
so the user chose the Yahoo fallback (same as D165). Data: Yahoo `MGC=F` / `MNQ=F`, 2-minute bars, 2026-11-03 to 2026-12-08
(continuous front month, NOT Databento volume roll). The 2019-2026 sim, pass %, bust %, days-to-pass and the 2019-23 / 2024-26 split
**could not be produced**; the built 71.4 % / 87-day row was not reproduced. Engines: `backend/app/engine/noise.py` and `candace_ict.py` unchanged
(2-min bars; CANDACE bar-count settings cover twice the live time). NOISE needs 10 prior sessions, so only about 15 sessions can trade. All simulated.

Settings: MGC = `mgc_noise_candace_cfg` (NOISE $250 stop, no lock, no Monday skip; CANDACE 08:20-11:00, cap 6 pt, hold 30 min, tol 0.7).
MNQ = fast pass (NOISE $100 stop, lock 100/10, Mondays off; CANDACE default). Costs per micro round trip: MGC $3.60, MNQ $2.00.

## Stand-alone, per micro (n is tiny, nothing here is significant)
| stream | trades | win % | PF | net $/micro | $/trade |
|---|---|---|---|---|---|
| MGC NOISE | 6 | 50.0 | 0.76 | -94 | -15.6 |
| MGC CANDACE | 13 | 53.8 | 2.22 | +273 | +21.0 |
| MNQ NOISE | 6 | 33.3 | 0.11 | -357 | -59.5 |
| MNQ CANDACE | 8 | 50.0 | 1.89 | +166 | +20.8 |

## A (MNQ only, N3 + C3) vs B (+ MGC 1 + 1), same window, full sizes, cushion brakes not applied
| | days with trades | net $ | worst day | max EOD drawdown | MLL $3,000 breach | days over 38 % day stop |
|---|---|---|---|---|---|---|
| A MNQ only | 7 | -573 | -900 | 1,118 | no | 0 |
| B MNQ + MGC | 16 | -393 | -946 | 1,213 | no | 0 |
| MGC add-on alone | 11 | +180 | -433 | 453 | no | 0 |

(Simplified: day P&L summed, EOD drawdown on the combined path; DLL, kill switch, room check and one-MGC-position rule not modelled separately;
no pass % or days-to-pass, the window is far shorter than one evaluation.)

## Verdict
**No measurable change can be claimed.** The add-on traded 9 more days, added +$180 (all from MGC CANDACE, 13 trades) and raised max drawdown by about $95 in a window
where MNQ NOISE lost. 6 to 13 trades per stream and a gold downtrend sample prove nothing, and no held-out 2024-26 test exists.
To answer the real question, unlock Databento (or supply MNQ.v.0 / MGC.v.0 1m 2019-2026) and run the specified A vs B sim.

Files: `scripts/addon.py` (run with `PYTHONPATH=backend:scripts`), `scripts/{lib,noise_candace,pull}.py` (copied from yf30), `results.json`. Raw CSVs in `data/` are not committed.

## Follow-up: MGC NOISE on its OWN eval account (no MNQ), old Databento stream (SIMULATED)
Script `scripts/db_mgc_own.py`, output `db_mgc_own.json`. Same simulator and rules; MNQ streams removed; MGC NOISE fixed micros ($250 stop each).
"Running" = never reached the target before the data ended (still open, not passed). Best rows per plan (all rows in the json):

| plan | MGC micros | pass % all | pass % 2021-23 | pass % 2024-26 | bust % 2024-26 | median days to pass | 5-yr profit |
|---|---|---|---|---|---|---|---|
| 25K | 1 | 16.6 | 0.0 | 29.5 | 3.0 | 56.5 | $3,060 |
| 50K | 2 | 20.8 | 0.0 | 36.8 | 0.0 | 75 | $6,119 |
| 100K | 2 | 18.1 | 0.0 | 32.1 | 0.0 | 227 | $6,119 |
| 100K | 4 | 14.3 | 0.0 | 25.3 | 5.9 | 60.5 | $12,238 |
| 150K | 2 | 58.6 | 0.0 | 69.5 | 0.0 | 482 (2024-26: 316) | $6,119 |
| 150K | 6 | 17.7 | 0.0 | 31.5 | 8.9 | 83.5 | $18,357 |

**Verdict: does not work as its own account.** MGC NOISE earns about $3.6 per trade per micro: too slow to reach the target in a
reasonable time, and it never passes in 2021-23 (it lost money then). Sizing up makes passes faster but more accounts bust and most
never finish. The 150K x2 row only "passes" after 1-2 years. Compare the MNQ 100K fast pass: 71.5 % in a median 88 days.
