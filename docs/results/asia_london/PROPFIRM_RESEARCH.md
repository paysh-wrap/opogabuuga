# Prop-firm-designed strategies: Asia gold (MGC) and NY MNQ
Date 2026-12-03. Confidence: LOW overall. Evidence is thin and mostly seller or affiliate content.

## Finding
After last30days (2 topics), 8 YouTube searches (2 transcripts fetched, others 429/junk) and 7 web searches, I found NO strategy that is mechanically specified AND designed around trailing/EOD DD + DLL + consistency AND has audited stats. Prop rules appear only as risk sizing (0.3-0.4% risk; daily lock; one trade per day), never as entry logic. Published prop pass-rate data: ~14% pass, ~7% of buyers paid (300k-account dataset, Finance Magnates; secondary); Topstep 16.8% of 2025 Combines passed, 33% of funded paid.

## Shortlist (ranked)
1. London breakout on gold (MGC). Source: https://www.mql5.com/en/blogs/post/777540. Range 03:00-08:00 server time (offset unknown), OCO stops at 08:00, stop = opposite side capped 0.6%, TP 2.5R, BE at 1.5R, flat 21:00, 1 trade/day, skip if range <0.30% or >1.60% of price. Claim: XAUUSD 2023-26, 715 trades, PF 1.38, ~49% wins, maxDD 17% at 1% risk; OOS 2026 PF 1.61 on 157 trades. Prop link: only sizing advice (0.3-0.4% risk for 10% limits). Bear: seller of the EA, tick-value bug disclosed, costs not stated, CFD not MGC, 17% DD at 1% risk would breach a $1,000 EOD DD at any real size.
2. One-trade-per-day + daily lock overlay on NOISE/CANDACE (design idea, not a strategy). Sources: https://propfirmapp.com/?p=353 and NinjaTrader prop risk articles. Designed around the consistency rule and DLL. Bear: no source tests it; our app already has day stops (D138 38% stop).
3. MFM "Mr. Futures Model" (NQ NY open). https://www.youtube.com/watch?v=WfC6NlhVENA. 4H FVG or opening gap as PD array, sweep required ("no sweep = no trade"), 1-3m inverse FVG or 1-5m CISD entry, stop at swing, target opposite liquidity, 1 trade/day, NQ or MNQ. Designed around payouts (one trade then stop). No stats beyond payout screenshots; 447 views. Bear: discretionary, overlaps CANDACE, survivorship.
4. Zarattini first-candle ORB on NQ. https://www.mql5.com/en/blogs/post/776235. First 5m candle direction, stop opposite extreme, 10R. NQ gross +0.131R (t=2.9, 23% hit, ~2,934 sessions 2015-26) but net +0.002R (t=0) after costs. Not prop-designed. Bear: net zero; recommend negative control only.
5. Asia sweep + BoS (Umar Punjabi). https://traderssecondbrain.com/strategies/gold-asia-sweep-break-of-structure. London 08:00-09:00, sweep of Asia high/low, 5m BoS, stop swing, 2R. Independent sim: 342 trades, 31% wins, PF 0.75, -$44k, 5 of 35 Topstep 50K starts passed. REJECT: it is a documented loser.

## Rejected
Y78RDx6Xnu0 (Lucid MGC eval pass) is a livestream with no rules. Asia-session videos (rwD2xx, xCgOd6, sFwdD6) claim $30-137k but transcripts were not obtainable (YouTube 429); unverified. PropFirmTrader video -pBW_lO3j84 ($700K payouts, "mathematical edge") gives no mechanical rules in the extracted text.

## Handoff
Rule sets A (London breakout), B (ORB control) and C (MFM) were sent to backtest agent a5a954c8a564283a6 with a daily-lock overlay. Its results go to YOUTUBE_RESULTS.md.
Raw: l30/prop-firm-*-raw.md, youtube/WfC6NlhVENA.en.txt.

## Backtest follow-up (agent a5a954c8a564283a6; UNVERIFIED, Yahoo data, 1 micro, 65/35 split; details in YOUTUBE_RESULTS.md section 6)
- A) MGC London breakout does NOT reproduce the seller's PF 1.38. 20:00-03:00 range, 1h, 2.4y: 486 trades, 40% win, PF 1.00, -$228, maxDD $6.9k (IS PF 0.94, OOS 1.07). 00:00-03:00: PF 0.94. 5m over 70 days looks positive but is noise (OOS 9-16 trades). MNQ same rule PF 0.94.
- B) First-candle ORB, 5m, 70 days, 47-48 trades: MGC 10R PF 1.69, 2R PF 1.40. MNQ 10R PF 1.22 IS but 0.65 OOS. Too small to contradict the paper's net +0.002R.
- C) MFM not coded (discretionary, overlaps CANDACE).
- Consistency overlay ($475/day): MNQ ORB has one day at 182-234% of net and 4 days above $475, so it fails a 40% rule. MGC ORB at 2R has largest day 38% of net.
- Verdict: none is an app candidate. This lowers the rank of shortlist item 1.
