# Creamer's rules, the live app, and a 5-year test (2026-12-28). UNVERIFIED

## Sources
Already in the repo: his 4 h 25 min course and four other videos. New: public write-ups of an interview and of his other channel videos
(pulseflowindicators.com/article-chris-creamer, skip.watch/en/PL7LKUsCgIQ, skip.watch/en/WwC-N2irZdE, videohighlight.com pages). YouTube refused
the captions from here (sign-in), so those videos were NOT read in full. The write-ups are second-hand and partly AI-made.
"How To Trade Order Flow In 2026 (4 Hours)" is by Jesse Rogers (Casper), not Creamer; Creamer's own is "Complete Orderflow Trading Course (AR Model)".

## His rules against the app
| His rule | App |
|---|---|
| 1h / 4h structure first | sent, decides A+; does not block |
| Discount outside value AND at fib 0.705-0.886; a close past 0.886 cancels | ANY one of fib / outside value / key level; the cancel is built |
| No trade in compression | built |
| Volume and negative delta stuck in the lower wick (long) | built in Pine; now also measured in the Lab |
| Next candle pulls back at once, the second push fails, flip = entry; stop beyond the failure | built (1-minute timing) |
| First 90 minutes, two losses and stop, 0-2 trades a day | two losses built; hours 09:30-15:30 + London and 4 a day are the owner's choice |
| 1.5-2R, target at swing / POC / value | 2R |
| Gamma (positive / negative, call wall, put wall) | not built: no data source |
| Continuation: return to a stacked-imbalance zone; big-trade acceptance | not built: needs rules from the full video and real footprint history |
| Under 20,000 contracts in 5 minutes = low participation, pass | was missing; now measured in the Lab (his chart is NQ, ours MNQ) |
| Funded account: target about 1:1; evaluation 1.5-2R | 2R everywhere; 1R now measured in the Lab |
| Big trades: 75+ contracts on 1 minute, 150+ on 5 minutes; a bubble alone is never a signal | not built: TradingView sends no single trades |
| Value migrating session to session (RTH / ETH / weekly) | prior levels only; tested below |
| Adds to winners | only in competitions, not on funded accounts; not built |
He says about himself: 60-65 % wins, 1.5-2R, profit factor near 1.8. Self-reported, not checked.

## 5-year test of the current rules: loses, on ESTIMATED delta
MNQ 1-minute bars, 2021-10 to 2026-10, 09:30-15:30, 1 micro, $2 cost a trade (`creamer_check/of.py`).
Not the live system: delta is guessed from the candle, no gold, no London, no overnight levels, no path filter, not compared trade by trade with the Pine script.

| Variant | 2021-23: trades / PF / net | 2024-26: trades / PF / net |
|---|---|---|
| Current rules | 469 / 0.76 / -1,736 | 669 / 0.76 / -2,994 |
| Current rules, no costs | 504 / 0.92 / -588 | 719 / 0.88 / -1,505 |
| Same moments, opposite side, no costs | 501 / 0.93 / -462 | 743 / 0.87 / -1,612 |
| First 90 minutes | 133 / 0.69 / -1,040 | 230 / 0.76 / -1,442 |
| Fib zone with the trend | 72 / 0.99 / -11 | 91 / 0.43 / -1,096 |
| Fib zone + outside value | 45 / 1.33 / +139 | 58 / 0.59 / -493 |
| Setup matches environment | 296 / 0.99 / -62 | 423 / 0.56 / -3,582 |
| Location, environment and 90 minutes together | 73 / 0.78 / -426 | 110 / 0.45 / -1,583 |
| Break-even at 1R | 473 / 0.82 / -1,808 | 681 / 0.91 / -1,550 |
| No break-even, no trail | 466 / 0.89 / -1,404 | 668 / 0.95 / -993 |
| Prior value migrating with the trade | 197 / 0.93 / -201 | 287 / 0.66 / -1,952 |
| Candle volume at or above usual | 280 / 0.88 / -572 | 449 / 0.84 / -1,378 |
| Target 1R | 478 / 0.79 / -1,545 | 686 / 0.77 / -2,930 |

The old bars carry only relative volume (recovered from VWAP), so his 20,000-contract limit cannot be tested on them.
About 45 variants were tried; none made money in both halves. With guessed delta the signal picks a side no better than the opposite
side, so the test says nothing good or bad about REAL footprint delta. It does mean no edge is shown yet.
"No break-even" was less bad in both halves here but had the larger drawdown in the 39-session replay (841 against 316), so it is only measured in the Lab.

## The 91-92 % pass rate
"Fast (evaluations) 91 %" in REFINEMENTS.md assumes that the profit of 39 sessions (57 trades, estimated delta) is the true edge. The
same table gives 58 % with half that edge and 15 % with none. It is not a forecast.
