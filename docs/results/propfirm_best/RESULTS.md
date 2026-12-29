# Best prop-firm strategies: second sweep (research only, 2026-12-04)

UNVERIFIED research. No app code, config or commit touched. Raw last30days output in `l30/` (6 topics, plus `raw_*` folders). Builds on asia_london, idea_sweep, new_strategies_v3, win_rate_world, pass_faster_filters; items already tested there are marked.

## Plain-English summary

- **I found no new strategy that is both credible and not already tested.** Of 17 items screened, 9 were already built or backtested in this repo (all flat, negative or noise), 4 do not fit Lucid rules, 3 have no usable rules or are marketing, and 1 (single-stock ORB) does not transfer to index futures.
- **Nothing published is verified for our setup.** Audited or firm-published numbers exist only for outcomes: Topstep 16.8% of 2025 Combines passed, 51.8% of individuals reached funded, 33.3% of funded traders were paid (secondary sites quoting Topstep's disclosure; I did not read Topstep's own report). No source publishes an audited per-trade win rate or R:R for any prop-firm strategy.
- **Every "best strategy" article is unsourced.** propfirmauthority.com lists 5 strategies with win rates of 45 to 70%, and states it cites no data, backtests or sample sizes. A "range scalp, 65-70% win, 1:1 to 1:1.5" breaks the R:R 1.75 pillar. A "news fade" breaks the Lucid news blackout.
- **last30days was thin again.** Reddit returned 0 (HTTP 403 block; I did not work around it), X is not enabled, YouTube transcripts are bot-blocked (0 of 3 had transcripts), TikTok found only out-of-window posts, and GitHub hit a 403 rate limit. What came back is titles, captions and web snippets.
- **Three testable leads remain, all low prior** (end of file). Candidate 1 is a size tilt, so it keeps every trade and does not lower the win rate by construction.
- Recommendation: build nothing. Candidate 1 needs only daily data already in `pass_faster_filters/data/`.

## Ranked table

Evidence: high = peer-reviewed/audited/regulator/firm-published; medium = working paper or independent replication; low = blog, video, marketing. "Verified" refers to the reported win rate/R:R.

| # | strategy | exact rules | source | evidence | reported win rate / R:R (verified?) | fits Lucid? | in app or tested in repo? | testable with our data? |
|---|---|---|---|---|---|---|---|---|
| 1 | Intraday momentum, first 30 min -> last 30 min | Long last half-hour if first half-hour return (incl. overnight) is positive, short if negative | Gao, Han, Li, Zhou, JFE 129 (2018) [link](https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414); Li-Sakkas-Urquhart 12 of 16 markets (ETF/equity) | high (peer-reviewed), but SPY/ETFs not futures | none reported; OOS R2 1.2% (verified in paper, not a win rate) | yes (flat by close, 1 position) | Tested: `docs/results/new_edge/RESULTS.md` (MNQ best-by-pick judge PF 1.08, 705 trades, 0 of 24 configs pass); `docs/results/session9/reports/momentum.md` (MNQ PF 0.87-0.89) | already done |
| 2 | Last-session momentum (hedging demand) | NQ 15:00-16:00 in sign of 09:30-15:00 return; GC 13:00 bar in sign of 08:20-13:00 | Baltussen et al. JFE 142 (2021) | high (paper); excludes costs | none (verified: no) | yes | Tested as D166 late-day leg: held-out PF 1.12, decaying, cost 5-10 pass pts (`new_edge/RESULTS.md`, `idea_sweep/RESULTS.md` row 5) | done |
| 3 | VWAP trend (Concretum) | Long above session VWAP, short below, VWAP trailing stop, QQQ/TQQQ | Zarattini and Aziz SSRN 2023 [link](https://concretumgroup.com/volume-weighted-average-price-vwap-the-holy-grail-for-day-trading-systems/) | medium: authors' in-sample Sharpe 2.1 (2018-23); a QuantConnect "VWAP_trend" report shows Sharpe -0.6 (rules unconfirmed); Quantpedia lists indicative 43% | not reported | yes | Tested: `session9/reports/momentum.md` section 3 and `lit.md` (verdict: filter only, D44 `filters.trend.vwap`) | done |
| 4 | First-candle ORB (5m) | Direction of first 5m candle, stop opposite extreme, 10R | mql5 post 776235 [link](https://www.mql5.com/en/blogs/post/776235) | low-medium: gross +0.131R, net +0.002R (t 0) | 23% hit; verified: no | MNQ: fails 40% rule (one day 182-234% of net) | Tested: `asia_london/PROPFIRM_RESEARCH.md` item 4 | done |
| 5 | Stocks-in-play ORB | 5m ORB on 20 stocks with highest relative opening volume (>=100%) | Zarattini, Barbon, Aziz 2024 SSRN [link](https://papers.ssrn.com/abstract=4416622); Sharpe 2.81 is a secondary summary | medium | none | no: single stocks, not MNQ/MGC | not applicable | no (needs stock universe) |
| 6 | Opening-range / first FVG scalp (1m) | 1m opening range, FVG, engulfing retest | traderssecondbrain [link](https://traderssecondbrain.com/strategies/1-minute-opening-range-fvg-engulfing-retest) | low-medium: independent sim says it loses on Nasdaq-100 and in all 34 markets tested | negative | yes, but loses | Related tests: `asia_london/SYNTHESIS.md` rows 10-11 (MNQ PF 0.73-1.07) | done |
| 7 | Gap fill / gap-fade | Fade common gaps, wait 15-30 min | Topstep Brokerage Gartley article; QuantVPS fill rates 30-40% / 70-80% / ~90% (uncited) | low | not reported | partly | Tested: `new_edge/RESULTS.md` (gap continuation/fade 96 configs, chance level); `session9/reports/lit.md` rejected | done |
| 8 | "5 best prop strategies" (breakout 55-60% 1:2, trend pullback 60-65% 1:2, range scalp 65-70% 1:1-1.5, news fade 45-50% 1:3, swing 50-55%) | rules vague (stops/targets mostly unspecified) | propfirmauthority.com [link](https://propfirmauthority.com/best-prop-firm-strategies-2026/) | low: page says no data or backtests | claimed only; verified: no | range scalp no (R:R < 1.75); news fade no (blackout); swing no (holds days) | breakout/trend families tested (`new_strategies_v3`, D49 trend-aligned) | not codable |
| 9 | Liquidity raid + market structure shift + return ("boring strategy") | sweep, MSS, return to level | Hamuzi video 32CSQ8BkGG8 (2.9k views; no transcript) | low | none | yes | In app: CANDACE ICT (D149/D154), `docs/CANDACE_ICT_RULES.md` | already built |
| 10 | NQ fair pricing theory ($1.2M payouts) | JJ's FPT | propfirmelite.com blog [link](https://www.propfirmelite.com/blog/nq-prop-trading-strategy-fair-pricing-theory) | low (payout claim, unaudited) | none | yes | In app: D142 `strategy.jj_fpt`, `docs/JJ_FPT_RULES.md` | already built |
| 11 | "1,000 hours on ONE Nasdaq strategy" ($700K payouts) | no rules extractable (transcript blocked, description is affiliate codes) | YouTube -pBW_lO3j84, 34.6k views | low | none | unknown | `asia_london/PROPFIRM_RESEARCH.md` rejected list | no |
| 12 | One strategy, one trade a day, $250 risk on 50K | sizing/discipline rule | TikTok @nqbandyman 7715127675194510606 (caption only; page returned no text) | low | none | yes | Day stop/max trades exist (D138); `asia_london` item 2 | design idea only |
| 13 | Overnight drift | Hold long overnight | Boyarchenko, Larsen, Whelan CEPR DP14462; arXiv 2604.13458 | medium-high (papers) | n/a | no: Lucid flat by 16:44, overnight not allowed | not tested (cannot trade) | no |
| 14 | Gold trend regime / "Forecast-to-Fill" | smoothed trend-momentum, Kelly sizing, ATR exits, daily bars | arXiv 2511.08571 [link](https://arxiv.org/abs/2511.08571) | low: v1 preprint, Sharpe 2.88 with 0.52% max DD, entry rules not stated, "$1B capacity" claim | none; verified: no | no (daily/multi-day, vol-targeted) | not tested | no rules to code |
| 15 | Gold real-yield / cross-asset regimes | monthly regime from real yields and Treasury momentum | Quantpedia summary; JIMF 2018 (monthly to 2y horizons) | medium for monthly horizon | n/a | no: not intraday | not tested | only as candidate 2 (daily bias) |
| 16 | Chinese gold/silver "night effect", first-half-hour momentum | first half-hour predicts day in SHFE metals | Glob. Finance J. 2025 (ideas.repec.org) | medium | n/a | no: different market and session | n/a | no |
| 17 | Same-hour continuation | mean return of same hour over prior 20 sessions | Heston, Korajczyk, Sadka, J. Finance 2010 | high (equities) | none | yes | NOT run (`idea_sweep/RESULTS.md` row 7, forwarded, no result) | yes, 60m 2.4y |

## What the outside world says about firm-level outcomes (context)

- Topstep 2025: 16.8% of Combines passed; 51.8% of individuals reached funded; 33.3% of funded traders were paid; 0.71% of starters reached Live Funded; 2024 (Business Insider): 12.4% and 28.3% ([tradecovex](https://tradecovex.com/guides/how-many-combines-passed-express-topstep-2025), [fortunly](https://fortunly.com/statistics/prop-firm-challenge-pass-rate-statistics/)). Medium: secondary quotes of firm disclosure. A "92.26% payout approval rate" on Topstep's site measures requests, not traders.
- LuxAlgo 38.1% Topstep 50K pass probability is a model, not outcome data.
- Lucid (third-party review sites, dated June-July 2026, conflicting): LucidPro funded consistency 40% of cycle profit; $500 minimum payout; 90% split. No source describes a Lucid-specific strategy. Not read directly from Lucid.
- The fundedtradingplus "16 million trades" PropIQ page returned HTTP 403 and a search found no figures; unverified.

## Verified versus marketing

- Verified or peer-reviewed: Gao et al. 2018, Baltussen et al. 2021, Heston et al. 2010, Boyarchenko et al. Their edges are small, gross of costs, and in our tests did not survive (rows 1-2).
- Authors' own backtests, not independently audited: Zarattini et al. (rows 3, 5), arXiv gold preprint (row 14).
- Marketing: every video, TikTok/Instagram reel and strategy-listicle in rows 8-12 (affiliate codes, payout screenshots, no stats).

## Top 3 new testable candidates (frozen rules for a backtest agent)

All are low prior. Each is untested in the repo. Pick window 2021-10..2023-12, judge 2024-01..2026-10, same gates as `pass_faster_filters/TILTS.md` (win rate not lower, P(<=60d) CI lower > 0, pass not worse than -2, Holm). Count all variants tried.

**1. Gamma-proxy NOISE size tilt (Baltussen mechanism).**
- Feature, from prior close: R = [stdev of last 5 QQQ daily log returns x sqrt(252) x 100] / ^VXN close. Daily data are in `docs/results/pass_faster_filters/data/`.
- Rule: R >= 1.0 -> NOISE size x1.5; R <= 0.6 -> x0.5; otherwise x1. Sizes via `max(1, round(N x m))`, then existing caps, D57 shrink, brake, DLL and day stops unchanged. CANDACE untouched.
- Also run the opposite sign as a control. Sim: `pass_faster_filters/tiltlib.py` patch; 150K and 100K rows.
- Why: Baltussen (JFE 2021) find intraday momentum concentrated on negative-gamma days; realized above implied is a crude proxy. Untested: TILTS covered RSI5, NR4/NR7, inverse-vol, VIX/VIX3M, not a realized/implied ratio. Risk: overlaps inverse-vol (already failed on pass); true gamma needs option open interest.

**2. Gold daily bias from yield and dollar (MGC add-on filter, information-coefficient test first).**
- Feature, at 08:00 ET: sign of prior-session change in ^TNX (10y yield) and DX-Y.NYB. Score = -sign(dTNX) - sign(dDXY) (range -2..2).
- Step 1 (no trading rule): on GC=F 60m (about 2.4 y), correlate Score with the 08:20-13:00 return; require same-sign correlation in pick and judge and |t| > 2 on pick before step 2.
- Step 2 only if step 1 passes: MGC trade in a direction opposite to sign(Score) is skipped (tighten-only), tested on whatever MGC NOISE/CANDACE trades exist.
- Why: macro link is well known but the JIMF 2018 and Quantpedia evidence is monthly, not intraday. Expect nothing. The 2026 gold spike dominates the sample.

**3. Same-hour continuation (Heston-Korajczyk-Sadka), first run.**
- On NQ=F and GC=F 60m: at 10:00 ET and 15:00 ET only, direction = sign of the mean return of that same hourly bar over the previous 20 sessions (zero -> no trade). Enter at bar open, hold one bar, flat at bar close; 1 micro; costs MNQ $2.00, MGC $3.60 round trip; one position.
- Pre-chosen hours only; report each separately, 2.4 y split at 2025-09.
- Why: only other zero-result item with a clean rule (previously forwarded, no output). Equity evidence only; a one-bar hold with 1 micro cannot fill an eval, so it is a diversifier test at best.

**Honest bottom line:** none of the three is likely to pass. If the user wants only candidates with a prior above noise, there are none.

## Method and limits

- last30days 4.9.0, window 2026-11-04 to 2026-12-04. Active sources: Reddit (blocked 403), TikTok, Instagram, YouTube, Hacker News, Polymarket, GitHub (403 rate limit), web. Topics: "best prop firm strategy 2026", "funded futures trader strategy that passed", "prop firm payout strategy NQ", "gold futures prop firm strategy", "trailing drawdown management strategy", "consistency rule prop firm how to pass". No cookies or workarounds. Hacker News returned unrelated stories.
- Web: 8 searches, 3 page fetches (propfirmauthority and arXiv succeeded; fundedtradingplus 403; TikTok page empty). Academic papers were read from search summaries, not full texts.
- No backtest was run in this task.
