# MGC add-on on Lucid Pro 100K fast pass: 30-day Yahoo test (SIMULATED, UNVERIFIED)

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
