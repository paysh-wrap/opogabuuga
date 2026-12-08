# AnkhReflect A4 self-test — 2026-12-07 (user's PC, NinjaTrader 8, Playback101)

RESULT: PASS — all 20 steps (snapshot, long market bracket + OCO, modify stop, cancel_all keeps protectives,
flatten, far limit + cancel_order, second bracket refused, SellShort bracket, flatten short).

Fixes found on the way (committed): self-test accepts Playback101 (no Simulated Data Feed option in this NT8);
position matched by symbol (Playback names the contract "MNQ DEC26", not "MNQ 12-26"; server already reads symbol first);
flatten fallback (NT's Account.Flatten timed out in Playback: "Close operation failed") — confirm flat, else cancel +
market close, else UnconfirmedError. NT still shows its own timeout dialog; the fallback closed the position.

Still open: pairing with Paytience (relay end to end), lost-connection test, paper sessions on the real Lucid account,
Live-Readiness Checklist. Multi-tenant (one add-on per tenant) = Part B phase 5, not built.
