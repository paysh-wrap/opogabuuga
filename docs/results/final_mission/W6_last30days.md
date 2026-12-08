# W6 last-30-days scan (seen 2026-12-08). INFORM ONLY. Mostly third-party sources; Lucid/CME primary pages could not be read directly.
last30days skill: all its sources need keys not present; used WebSearch/WebFetch only.

## Summary
- No confirmed Lucid rule change in the window. A tracker (proptradingvibes.com/changelog/lucid-trading, UNCONFIRMED) lists "LucidDaily: EOD drawdown now an option" (2026-11-01) and "max 5 payouts, repeatable bonus for live rules" (late Oct). Stricter KYC for some new traders since 2026-07-23 (propfirmmatch.com). Third-party sites disagree on payout consistency figures (20% vs 40%): verify in the Lucid help center; app assumes 40% (35% legacy).
- Automation: Lucid help center "permitted activities" (intercom.help/lucid-trading/en/articles/11404728) reportedly allows bots/copiers; user remains responsible for software errors; HFT prohibited; microscalping (>50% profit from <=5 s trades) flagged. Matches app's D8 hold rule. Not re-read from primary.
- Platform: Tradovate API add-on ($25, $1,000 min, CME license) article updated Sep 2026 (crosstrade.io/blog/tradovate-api-add-on-fee-cme-license-webhook); prop accounts generally cannot buy API access. Supports the NT8 add-on route (D194). No Nov 2026 change found.
- CME: official calendar (cmegroup.com/tools-information/holiday-calendar) lists Christmas 24-26 Dec 2026, New Year 31 Dec-1 Jan, MLK 17-19 Jan 2027; exact hours finalized ~2 weeks prior. Third party (crosstrade.io/blog/cme-trading-hours-2027): Dec 31 normal; Jan 1 closed; Jan 18 MLK early halt 12:00 CT equity (13:00 ET) / MGC 13:30 CT (UNCONFIRMED). One source: Christmas Eve index close 12:15 CT (13:15 ET) matches file.
- No CME margin/fee/spec change found for MNQ/MGC (not exhaustively searched).

## Needs action?
| Item | Action | Status |
|---|---|---|
| early_closes.yaml lacks 2027-01-01 (closed) and 2027-01-18 MLK (13:00 ET equity; MGC maybe 14:30 ET) | add dates | UNCONFIRMED, recheck CME ~Jan 4 |
| 2026-12-31 | none, normal session | third-party only |
| Lucid LucidDaily EOD option (Nov 1) | none if EOD already assumed; confirm in dashboard | UNCONFIRMED |
| Payout consistency discrepancy across sites | verify with Lucid support | UNCONFIRMED |
| Policy risk: bots allowed but user liable; get written support confirmation for the NT8 bridge | low | third-party |
| Plan files 25k/100k | no change evidenced | - |
