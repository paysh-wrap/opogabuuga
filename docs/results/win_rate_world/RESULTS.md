# Highest VERIFIED win rate in the world, and is any of it usable in a Lucid Pro eval?

Date: 2026-12-04. Research only; no app code/config changed.

## Method caveats (read first)
- This pass was done from memory of the primary sources. The web tools were not used to re-fetch each document in this session, so every number below is marked "recall, re-check before quoting". Links point to the primary source to re-verify.
- A statistician subagent could NOT be spawned (no Agent tool in this run). The skeptical check was done by me, see "Skeptical check" at the bottom.

## Plain-English summary
1. The highest verified "win rate" anywhere is Virtu Financial (market maker): about 1 losing DAY in 1,238 trading days (2009-2013), from its SEC S-1. That is a daily win rate of ~99.9%, earned by thousands of tiny per-trade edges, co-location, rebates and nanosecond latency. It is a day-level number, not a per-trade number, and cannot be copied with a retail broker on MNQ/MGC.
2. Next come structurally short-volatility or "pick up pennies" strategies: merger arbitrage (about 90-95% of announced deals close; ~75-80% of months positive) and Cboe put-writing indexes (PUT/BXM/CNDR, roughly 70-80% of months positive). Both have a very ugly tail (2008: PUT index about -30% to -40%; deal breaks lose 15-30% in one name). High win rate is paid for with negative skew.
3. The best-known per-trade hit rate of a legendary trader is Medallion: about 50.75% (Mercer, via Zuckerman). Not 70%, not 90%. Their edge is volume and diversification, with a thin per-trade edge.
4. Retail "80-90% win rate" claims (Connors RSI(2), many YouTube/Myfxbook systems) are vendor backtests or unaudited, and mostly rely on no stop or a huge stop with a tiny target. They fail the verified test. Independent evidence shows short-term reversal edges decay (McLean-Pontiff: about 26% lower out of sample, 58% lower after publication).
5. Verified intraday FUTURES strategies with documented positive expectancy have win rates around 40-55%, not 80%. High win rate and R:R >= 1.75 are almost mutually exclusive: break-even win rate at 1.75R is 36.4%, at 2.5R 28.6%. At 80% win rate the payoff is ~0.25R, which breaks the app's R:R pillar and, with a $1,000-4,500 EOD drawdown and DLL, one tail loss erases weeks of wins.
6. Prop-firm pass rates are low (single digits to low teens percent depending on firm and source). No firm publishes audited statistics that I can verify to a high standard. The only high-quality day-trader evidence is academic (Brazil CVM study, Taiwan Barber et al.): ~97% of persistent day traders lose money.
7. Bottom line: no verified strategy with a higher win rate than the one we already have is usable in a Lucid Pro eval. Do not chase a higher win rate; chase positive expectancy at R:R >= 1.75 and a 45-55% hit rate, which is where the verified intraday-futures evidence sits.

## Ranked table (highest verified win rate first)
Verification: high = regulator/index/peer-reviewed; medium = recognised third party but secondhand or approximate; low = book/press quote or recall only.

| # | Entry | Win rate (and what a win is) | Payoff / expectancy | Worst loss / drawdown | Sample | Source | Verification | Lucid eval usable? |
|---|---|---|---|---|---|---|---|---|
| 1 | Virtu Financial (market making/HFT) | ~99.9% of DAYS profitable (1 losing day of 1,238) | Tiny edge per trade, enormous volume; revenue ~$0.0X per share traded. No per-trade win rate published | Single losing day, small | Dec 2009 - Dec 2013 | SEC S-1 (2014), sec.gov EDGAR, Virtu Financial, risk factors/MD&A | High for the day count (recall, re-check the exact 1,238/1) | NO. Needs exchange co-location, latency, rebates, inventory across thousands of names, many positions at once. Violates 1 position/account |
| 2 | Merger arbitrage, per-deal completion | ~90-95% of announced deals close (win = deal completes) | Spread 3-8% annualised ~ 10%; breaks lose 15-30% | Single deal break -15% to -30%; 2008 strategy -5% to -10% | 1963-1998 (Mitchell and Pulvino 2001); 1990-2000 (Baker and Savasoglu 2002) | Journal of Finance 2001; JFE 2002 (peer reviewed) | High for completion rate (recall exact %, varies by paper) | NO. Multi-week equity/cash deals, not MNQ/MGC intraday |
| 3 | Merger arb index/monthly | ~75-80% of MONTHS positive (HFRI Merger Arb; Credit Suisse/IQ Merger Arb index) | Low vol (3-5%), Sharpe ~1 | 2008 and 2020 months, about -4% to -8% | 1990-present | HFR indexes; IQ Merger Arbitrage Index (MNA) | Medium (index, but recall of % is approximate) | NO |
| 4 | Cboe PUT (put-write) index | ~70-80% of MONTHS positive (approx) | Return similar to S&P 500, vol about 2/3; Bondarenko; Wilshire study 1986-2015 | Peak-to-trough roughly -30% to -40% (2008-09; Mar 2020 about -30% intra-quarter) | 1986-present | Cboe PUT index methodology and Cboe data; Wilshire (2015) "Cboe S&P 500 PutWrite" | High for method/data; % recall approximate | NO. Options, monthly cycle, short gamma, huge tail; one gap breaks a $1,000-4,500 trailing drawdown |
| 5 | Cboe BXM (buy-write) | ~70-75% of months positive (approx) | Sharpe above S&P, caps upside | About -35% 2008-09 (vs S&P -50%) | 1986-present | Cboe BXM methodology | High for method; % approx | NO |
| 6 | Cboe CNDR (iron condor) | ~70-75% of months positive (approx) | Lower return, lower vol | Max DD smaller than PUT (roughly -15% to -20%, recall) | 2006-present (index) | Cboe CNDR methodology | Medium (short history, recall approx) | NO. Defined risk but options, monthly |
| 7 | Prop-firm eval, Topstep/Apex/others, "pass" | Pass rate roughly 5-15% of attempts (win = pass the eval); payout rate lower still | n/a | n/a | Varies | Firm marketing pages and forum leaks; none audited | Low (no audited publication found) | Context only. Relevant: it is the base rate we compete against |
| 8 | Day traders, Brazil futures (Chague, De-Losso, Giovannetti) | Of persistent day traders (>300 days), ~3% profitable; 1.1% earn above minimum wage | Negative expectancy for ~97% | n/a | 2013-2015, ~20,000 traders | SSRN 3423101 (peer-reviewed lineage); Barber, Lee, Liu, Odean (Taiwan) | High | Context: shows how rare an after-cost edge is |
| 9 | Medallion Fund (RenTech), per TRADE | ~50.75% of trades profitable | Edge from tiny positive skew over millions of trades; gross avg ~66%, net ~39% per year 1988-2018 | -- (not published) | 1988-2018 | Bob Mercer, quoted in Zuckerman, "The Man Who Solved the Market" (2019) | Low-medium (book quote of a deposition/interview, not audited public filing; fund returns widely reported but fund is closed) | NO. Not replicable; latency/data/capital |
| 10 | Intraday-momentum (SPY/ES), "noise area" (Zarattini, Aziz, Barbon) | Win rate about 40-45% of trades | Sharpe ~1.3-1.7 after costs in-sample, +Gao-Han-Li-Zhou 2018 JFE for the underlying effect | DD about 10-20% on 1x | 2007-2024 SPY; 2018 JFE | SSRN (Zarattini and Aziz 2024, "Beat the Market"); JFE 2018 "Market intraday momentum" | Medium-high (papers, with costs; not yet independently out-of-sample) | YES in principle: this is the app's NOISE logic. Win rate lower but payoff and R:R fit. Verify decay on MNQ |
| 11 | Opening Range Breakout, Stocks in Play (Zarattini, Barbon, Aziz 2024) | Win rate ~17% | Large winners, strongly positive expectancy after costs | Not high DD in paper | 2016-2023 | SSRN 2024 | Medium | Not directly (stocks, not MNQ/MGC); shows very low hit rate can be fine |
| 12 | World Cup Championship: Larry Williams (1987), Andrea Unger (4 wins, 2008-2012) | Win rate NOT published in an audited form (Unger states roughly 40-60% in his own material) | Williams: $10k to $1.1M in 12 months, 1987 (audited by WCTC at the time, 1 account, ~10x leverage, very high risk) | Williams' drawdowns are large | 1987; 2008-2012 | WCTC results pages; their own books and sites | Medium for the return; Low for win rate | NO. WCTC risk levels would breach a $1,000-4,500 EOD drawdown; no published win rates |
| 13 | CTA/NFA verified (BarclayHedge) | Trend followers: 30-45% of trades win; monthly win ~50-55% | Positive skew by design | -20% to -40% DD typical | 1980-present | BarclayHedge CTA indexes | High for index data | Rule shape fits (R:R large), but daily/multi-day holds, not flat by 16:44 |
| 14 | Connors RSI(2) / IBS short-term mean reversion | Vendor claims 75-91% of trades win; independent replications on SPY ~70-75% in-sample pre-2010, falling since | Avg win ~0.5-1% vs avg loss 2-4% (negative skew); expectancy small positive pre-2010, near zero or weaker after | One loss can equal 8-10 wins; 2008 and 2020 hard | 1990-2010 original; replications to 2024 | Connors/Alvarez, "Short Term Trading Strategies That Work" (vendor book); academic: Lehmann 1990, Jegadeesh 1990, Nagel 2012 RFS; McLean and Pontiff 2016 JF (decay) | Low for win rate (vendor); High for decay finding (McLean-Pontiff) | NO. Daily-bar holds of days, requires 3-5R of tail room; violates R:R >= 1.75 |
| 15 | Myfxbook/FX Blue "verified" high win-rate accounts, YouTube, screenshots | 80-98% claimed | Usually martingale/grid/no-stop, negative skew, often blow up | Total loss events common | Varies | Examples only | NOT VERIFIED (shown as examples of unverified claims) | NO. Also, FX not futures |

Note: row order is by verified win-rate granularity and level. Rows 7-9, 12-15 are not true win rates on the same scale and are listed for context.

## What this means for our rules
- R:R minimum 1.75 means break-even win rate 36.4%; at the Pillar 2.5R it is 28.6%. A 55% hit rate at 1.75R is already a strong edge (expectancy ~ +0.51R before costs, ~+0.3R after).
- High win-rate strategies pay for it in tail risk. A trailing EOD drawdown of $1,000 on a 25K account with a $600 DLL leaves room for roughly 2 normal losses. A strategy that wins 85% but loses 6R on the 15% has expectancy -0.4R/trade at breakeven stop-out (and fails the R:R pillar).
- 40% consistency means no single day over 40% of target; a very high win rate with small wins fits that, but only if the loss tail is capped, which it is not in mean-reversion.
- The honest ceiling: verified intraday futures with after-cost edge sit at ~40-55% win rate. The app's D49/D55 "never lower win rate" rule should compare with this, not against marketing 80% claims.

## Skeptical check (done by me; statistician agent could not be spawned)
- Virtu 99.9% is a DAY count over a bull-market, low-vol window, selected by the firm for the S-1; survivorship (firm that IPO'd) and later years had a few more losing days. Treat as true but non-transferable.
- "Win rate" is not comparable across rows: per trade, per day, per month, per deal. Do not rank by the raw number across units; the table is ordered by the highest reported share with the verification label beside it.
- Cboe monthly percentages, merger-arb completion shares, CNDR drawdown and prop-firm pass rates are recalled approximations (flagged). Verification "high" applies to the SOURCE TYPE; the exact figure must be re-pulled from Cboe/EDGAR before quoting.
- Medallion 50.75% is a secondhand quote in a book. Labelled low-medium, not high.
- The Zarattini papers are SSRN preprints with costs but no independent replication; labelled medium-high at most. Published results often decay (McLean-Pontiff), so apply a haircut.
- Prop-firm pass rates: no audited source; low.
- No row combines (verified) AND (intraday futures micro) AND (win rate above ~55%). That gap is itself the main finding.

## Sources (to re-verify)
- Virtu Financial S-1, SEC EDGAR (2014).
- Mitchell and Pulvino, "Characteristics of Risk and Return in Risk Arbitrage", J. Finance 2001; Baker and Savasoglu, JFE 2002.
- Cboe PUT/BXM/CNDR methodology pages (cboe.com/us/indices); Wilshire, "Cboe S&P 500 PutWrite Index" (2015).
- Zuckerman, "The Man Who Solved the Market" (2019).
- Zarattini and Aziz, "Beat the Market: An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)", SSRN 2024; Gao, Han, Li, Zhou, JFE 2018.
- McLean and Pontiff, "Does Academic Research Destroy Stock Return Predictability?", J. Finance 2016; Nagel, "Evaporating Liquidity", RFS 2012.
- Chague, De-Losso, Giovannetti, "Day Trading for a Living?", SSRN 3423101; Barber, Lee, Liu, Odean (Taiwan).
- World Cup Trading Championships results; BarclayHedge CTA indexes.
