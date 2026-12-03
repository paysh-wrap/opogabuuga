# YouTube strategy test (Asia gold + NY NQ) - UNVERIFIED, Yahoo data

Code: `yt_bt.py` (reuses `bt.py` loaders, costs and `stats`); raw rows `yt_results.csv`. Same conventions as RESULTS.md: MGC $10/pt, $1.60 RT + 1 tick each side ($3.60); MNQ $2/pt, $1.00 RT + 0.25 pt each side ($2.00); one trade/day; stop checked before target in a bar; 1 micro. Pick on first 65% of days, judge on last 35%. Entries at bar close (market) or at the stated limit price; never intrabar-optimistic.
**Data warning:** every NY rule needs 5m bars and the 5m file has only ~70 sessions (2026-09-24 to 2026-12-03; IS cut 2026-11-09, so OOS = about 15 trades). 1h bars (2.4 years) were only usable for the Asia rule, and only as a proxy. Nothing below can prove or refute an edge. Yahoo continuous futures are unrolled.

## 1. Rules per video (ET)

| Video | Mechanical rules stated | Claimed results | Discretionary / [GAP] | Coded? |
|---|---|---|---|---|
| NC8-iqmSiyw gold Asia, "no losing day" | Asia opens 20:00 (indicator; London 02:00, NY 09:30). Mark prior NY/London session highs/lows and prior-day high/low on 15m. Direction = toward the NEARER session extreme, in line with the trend; 50% of the prior range and 15m/1h FVG as confluence. Entry on 1m/5m FVG "respected or inverted". | Green every day of 2026 except one -$2 day; two payouts (screenshots). Admits blowing a 100K and a CPI eval. | Trend ("look at the chart like a baby"), which extreme, confluence, FVG respect/inversion, stop and target [GAP], exit time [GAP]. | No (discretionary) |
| jHEXI0JQtn0 Asia gold ORB, 7.29 PF | Session 18:00-01:00 (no Sunday session). Range = first 30m candle (18:00-18:30) high/low. On 5m, first candle whose body closes outside the range = entry in that direction. Stop = range midpoint. Take profit "2.2, 2" [GAP: 2.2 and 2.0 R? long/short? ticks?]. Exit at 01:00. 1 contract, no scale-out. Commissions/slippage were 0 in his report. | 365d: 206 trades, win 37%, PF 1.30, DD $2,776. ~6.5mo: PF 1.48, 39.5% win. 90d: PF 2.74, 53%. 30d: 17 trades, 70.6% win, PF 7.29, DD $497. He re-optimises weekly and says it often fails for months. | "Part of body outside" interpreted as close outside. TP value. | Yes (30m range on 5m, 70d; 1h-range proxy on 2.4y; TP 1.5/2.0/2.2R) |
| fw9HYrSBVo0 5m gold, $325k payouts | Interview: top-down 1D/4H bias, daily/London/NY/weekly/monthly opens marked, supply/demand zones, "series of lows holding, highs failing" on 5/15m, 5m entry model. No set window. | Payout claim only | Everything: "guidelines rather than strict rules" | No |
| DQUm5RFZEZY 15m ORB, 1,670 days | 09:30 15m candle high/low. First candle close (timeframe [GAP], 5m assumed) above = buy, below = sell. Stop = opposite side of range. Target 1.5R. One trade/day, flat 16:00. Filter variant: 1h price vs EMA50 (trend only). | NQ 2020-2026: 1,670 trades, 50% win, +$10,440 at $100 risk, PF 1.15, DD $1,730, 8-loss streak, 6 of 7 years green (2020 red). Trend filter $4,960; fake-breakout fade -$220. Gold: +$5,030, 13-loss streak. | Candle timeframe for the close | Yes (5m) |
| Qxlu8v_6G3Y First Candle Rule | 09:30-09:45 candle high/low. On 5m wait for a 3-candle FVG where one candle closes outside the range. Limit order on the FVG (edge [GAP]), stop at candle 1 extreme, target fixed 2R. <90 min/day. | Last month 1 NQ: 16 trades, 81% win, +$15,455, DD $1,635. | Limit price edge, cancel time [GAP], "expansive" candle | Yes (5m; near-edge limit, cancel 11:00) |
| mzFXoK2pbNE scalp "works every day" | 09:30-09:35 candle high/low. On 1m, a break that closes outside with a 3-candle FVG; enter when candle 3 closes; stop at base of the breaking candle; target fixed 2R. If no FVG, wait for retest + FVG. | One month 1 NQ: several $ thousand per week ("$5,600 over a few weeks"), 29 min of trading over 3 days = $3,800. | Needs 1m data; retest branch | Only a 5m proxy (not the 1m rule) |
| deymRD3kSD0 15m ORB | 09:30 15m range (UTC-4). 5m close outside = trend. Entry on a pullback: top line (strong impulse), midline (medium) or bottom line (weak), ideally in a demand zone; stop below range bottom and demand; target "recent price"; no massive range, no big candles, only before 12:00. 200 EMA as context. | None quantified (claims $700k withdrawn) | Impulse strength, demand zone, target, "massive" | Partial proxy: limit at midline or top line, stop beyond far side of range, target 1.5/2R, until 12:00 |
| QmPUp9ISuDw 3 ORB strategies | First ~30 min range, trade the break "once price confirms momentum". Applies to individual in-play stocks (exhaustion gaps, continuation, catalysts). | None | No stop, target, filter or window; stock selection is discretionary | No |
| THNYhpBTu-s 10AM setup | 09:30-10:00 builds bias (accumulate/manipulate); after displacement, enter the retrace into a 1/5/15m FVG; stop beyond FVG/old low; target next liquidity. | None | Daily bias (4H FVG), displacement, which liquidity | No |

## 2. Results (1 micro, costs included)

| Sym | Strategy | n | win% | PF | net $/micro | maxDD $ | IS n / PF / net$ | OOS n / win% / PF / net$ / DD$ |
|---|---|---|---|---|---|---|---|---|
| MNQ | DQ 15m ORB rr1.5 | 47 | 36.2 | 0.92 | -704 | 3310 | 32 / 0.68 / -1856 | 15 / 46.7 / 1.34 / +1152 / 1008 |
| MNQ | DQ 15m ORB rr2.0 | 47 | 36.2 | 0.96 | -336 | 3001 | 32 / 0.73 / -1524 | 15 / 46.7 / 1.35 / +1188 / 1008 |
| MNQ | DQ 15m ORB rr1.5 +1h EMA50 | 23 | 39.1 | 1.08 | +326 | 1631 | 17 / 1.09 / +252 | 6 / 50.0 / 1.06 / +74 / 630 |
| MNQ | QX first-candle FVG limit rr1.5 | 21 | 38.1 | 0.82 | -542 | 1509 | 14 / 0.45 / -1122 | 7 / 57.1 / 1.57 / +580 / 402 |
| MNQ | QX first-candle FVG limit rr2.0 | 21 | 28.6 | 0.75 | -876 | 1822 | 14 / 0.39 / -1377 | 7 / 42.9 / 1.41 / +502 / 582 |
| MNQ | QX FVG limit@mid rr2 | 19 | 26.3 | 0.73 | -750 | 1634 | 12 / 0.27 / -1287 | 7 / 42.9 / 1.52 / +537 / 535 |
| MNQ | MZ 5m-proxy FVG rr1.5 | 47 | 34.0 | 0.78 | -1552 | 2096 | 31 / 0.78 / -820 | 16 / 31.2 / 0.78 / -732 / 2096 |
| MNQ | MZ 5m-proxy FVG rr2.0 | 47 | 29.8 | 0.77 | -1642 | 2096 | 31 / 0.79 / -788 | 16 / 25.0 / 0.76 / -854 / 2096 |
| MNQ | DEY 15m ORB retest@mid rr1.5 | 25 | 32.0 | 0.77 | -622 | 1405 | 16 / 0.64 / -538 | 9 / 33.3 / 0.93 / -84 / 436 |
| MNQ | DEY 15m ORB retest@mid rr2.0 | 25 | 28.0 | 0.78 | -590 | 1621 | 16 / 0.43 / -875 | 9 / 33.3 / 1.24 / +285 / 436 |
| MNQ | DEY 15m ORB retest@top rr1.5 | 43 | 39.5 | 1.05 | +346 | 1754 | 31 / 1.08 / +366 | 12 / 41.7 / 0.99 / -21 / 1496 |
| MNQ | DEY 15m ORB retest@top rr2.0 | 43 | 37.2 | 1.07 | +564 | 1754 | 31 / 0.98 / -83 | 12 / 41.7 / 1.22 / +646 / 1496 |
| MNQ | DEY retest@mid rr2 +EMA200 5m | 17 | 35.3 | 0.91 | -144 | 1024 | 13 / 0.6 / -452 | 4 / 50.0 / 1.77 / +308 / 171 |
| MNQ | JH Asia ORB 1h-range(proxy) mid-stop rr1.5 [1h 2.4y] | 441 | 43.5 | 0.97 | -708 | 2565 | 278 / 0.92 / -817 | 163 / 42.9 / 1.01 / +109 / 2236 |
| MNQ | JH Asia ORB 30m-range mid-stop rr1.5 [5m 70d] | 39 | 46.2 | 1.46 | +1089 | 491 | 25 / 2.5 / +1350 | 14 / 35.7 / 0.82 / -262 / 491 |
| MNQ | JH Asia ORB 1h-range(proxy) mid-stop rr2.0 [1h 2.4y] | 441 | 42.0 | 0.99 | -174 | 2693 | 278 / 0.92 / -814 | 163 / 40.5 / 1.06 / +640 / 2268 |
| MNQ | JH Asia ORB 30m-range mid-stop rr2.0 [5m 70d] | 39 | 43.6 | 1.8 | +1961 | 491 | 25 / 2.92 / +1865 | 14 / 35.7 / 1.07 / +96 / 491 |
| MNQ | JH Asia ORB 1h-range(proxy) mid-stop rr2.2 [1h 2.4y] | 441 | 41.3 | 0.91 | -1842 | 2874 | 278 / 0.89 / -1134 | 163 / 39.9 / 0.94 / -709 / 2176 |
| MNQ | JH Asia ORB 30m-range mid-stop rr2.2 [5m 70d] | 39 | 43.6 | 1.97 | +2365 | 491 | 25 / 3.19 / +2126 | 14 / 35.7 / 1.16 / +239 / 491 |
| MGC | DQ 15m ORB rr1.5 | 48 | 47.9 | 1.22 | +871 | 903 | 32 / 1.13 / +355 | 16 / 56.2 / 1.39 / +516 / 903 |
| MGC | DQ 15m ORB rr2.0 | 48 | 43.8 | 1.17 | +740 | 1045 | 32 / 0.95 / -152 | 16 / 56.2 / 1.68 / +892 / 903 |
| MGC | DQ 15m ORB rr1.5 +1h EMA50 | 30 | 46.7 | 1.1 | +252 | 1020 | 16 / 0.83 / -248 | 14 / 57.1 / 1.46 / +500 / 903 |
| MGC | QX first-candle FVG limit rr1.5 | 22 | 50.0 | 1.24 | +230 | 510 | 17 / 1.03 / +23 | 5 / 80.0 / 2.49 / +207 / 139 |
| MGC | QX first-candle FVG limit rr2.0 | 22 | 45.5 | 1.39 | +413 | 630 | 17 / 1.09 / +86 | 5 / 80.0 / 3.36 / +327 / 139 |
| MGC | QX FVG limit@mid rr2 | 19 | 36.8 | 1.07 | +64 | 525 | 15 / 0.82 / -140 | 4 / 75.0 / 2.92 / +204 / 106 |
| MGC | MZ 5m-proxy FVG rr1.5 | 47 | 48.9 | 1.39 | +878 | 847 | 31 / 1.93 / +1025 | 16 / 43.8 / 0.87 / -147 / 847 |
| MGC | MZ 5m-proxy FVG rr2.0 | 47 | 42.6 | 1.59 | +1424 | 847 | 31 / 2.15 / +1396 | 16 / 37.5 / 1.02 / +27 / 847 |
| MGC | DEY 15m ORB retest@mid rr1.5 | 23 | 52.2 | 1.63 | +497 | 386 | 16 / 0.9 / -69 | 7 / 85.7 / 8.54 / +566 / 75 |
| MGC | DEY 15m ORB retest@mid rr2.0 | 23 | 43.5 | 1.46 | +433 | 386 | 16 / 0.91 / -73 | 7 / 71.4 / 3.93 / +505 / 98 |
| MGC | DEY 15m ORB retest@top rr1.5 | 36 | 41.7 | 1.15 | +357 | 1003 | 27 / 0.94 / -119 | 9 / 55.6 / 1.9 / +476 / 383 |
| MGC | DEY 15m ORB retest@top rr2.0 | 36 | 38.9 | 1.19 | +459 | 964 | 27 / 1.11 / +219 | 9 / 55.6 / 1.46 / +241 / 383 |
| MGC | DEY retest@mid rr2 +EMA200 5m | 16 | 56.2 | 2.03 | +555 | 193 | 10 / 1.9 / +332 | 6 / 66.7 / 2.29 / +223 / 98 |
| MGC | JH Asia ORB 1h-range(proxy) mid-stop rr1.5 [1h 2.4y] | 458 | 42.6 | 1.21 | +4786 | 2233 | 293 / 1.07 / +765 | 165 / 44.2 / 1.35 / +4020 / 1862 |
| MGC | JH Asia ORB 30m-range mid-stop rr1.5 [5m 70d] | 39 | 46.2 | 1.22 | +339 | 563 | 25 / 1.17 / +131 | 14 / 42.9 / 1.27 / +208 / 200 |
| MGC | JH Asia ORB 1h-range(proxy) mid-stop rr2.0 [1h 2.4y] | 458 | 40.4 | 1.23 | +5253 | 1423 | 293 / 1.08 / +931 | 165 / 42.4 / 1.37 / +4321 / 1332 |
| MGC | JH Asia ORB 30m-range mid-stop rr2.0 [5m 70d] | 39 | 43.6 | 1.44 | +706 | 526 | 25 / 1.2 / +169 | 14 / 42.9 / 1.71 / +537 / 169 |
| MGC | JH Asia ORB 1h-range(proxy) mid-stop rr2.2 [1h 2.4y] | 458 | 40.2 | 1.21 | +4877 | 1522 | 293 / 1.08 / +879 | 165 / 42.4 / 1.34 / +3998 / 1522 |
| MGC | JH Asia ORB 30m-range mid-stop rr2.2 [5m 70d] | 39 | 41.0 | 1.29 | +481 | 584 | 25 / 1.16 / +140 | 14 / 42.9 / 1.45 / +342 / 169 |

"JH ... [1h 2.4y]" = range is the whole 18:00 hourly bar (not 30m), entry on 1h close: a proxy. "JH ... [5m 70d]" = the video's 30m range with 5m closes. IS/OOS cut on 5m runs is 2026-11-09, on 1h runs 2026-02-02. MGC NY rows are extra (DQUm tested gold too); the user focus for NY is MNQ.

## 3. Claimed vs measured

- **jHEXI Asia gold ORB**: the only one with a result that survives. MGC 1h-range proxy over 2.4 years: 458 trades, win 40-43%, PF 1.21-1.23, +$4.8k to +$5.3k per micro, max DD $1.4-2.2k, IS PF 1.07-1.08, OOS PF 1.34-1.37 (+$4.0k-4.3k). The 30m/5m version over 70 days: 39 trades, PF 1.22-1.44, IS and OOS both positive. This agrees with his honest 365-day PF of 1.30 and not with the 7.29 (30 days, 17 trades, optimised weekly). The edge is roughly 0.1R per trade and the IS-to-OOS lift is partly a regime effect (gold's 2026 run). Notice that RESULTS.md cand 4 (Tokyo 19:00 ORB, 1h) was flat; the difference here is the midpoint stop at the 18:00 range with a 2R target, which makes risk about half the range. MNQ Asia is noise (PF 0.91-0.99 over 2.4 years; the 5m PF 1.5-2.0 collapses to 0.8-1.2 OOS).
- **DQUm 15m ORB**: claim NQ 50% win PF 1.15 over 1,670 days. Measured on 70 days MNQ: 47 trades, 36% win, PF 0.92-0.96 (IS 0.7, OOS 1.34 on 15 trades). Win rate gap is within sampling error (47 trades), so neither confirmed nor refuted. MGC: PF 1.17-1.22, +$740-870, win 44-48% (claimed gold edge is thin; consistent in sign). EMA50 filter: smaller sample, no improvement, matching his finding that it halves profit.
- **Qx First Candle Rule**: claimed 81% win. Measured MNQ 21 trades, 29-38% win, PF 0.75-0.82, negative in IS, positive in OOS on 7 trades. Not reproduced. MGC looks good (PF 1.24-1.39, OOS 5 trades) but is far too small a sample.
- **mz scalp**: only a 5m proxy of a 1m rule, MNQ PF 0.77-0.78 in both halves. Not a fair test of the video; gold PF 1.4-1.6 in IS and about 1.0 OOS.
- **deymRD proxy**: MNQ midline retest PF 0.77, top-line retest PF 1.05-1.07 (43 trades, OOS 12 trades). Weakly flat. The real rule is discretionary.
- **NC8, fw9, QmPUp, THNY**: not testable. Their "results" are payout screenshots or no numbers.

## 4. Would the NY rules add to what the app runs on MNQ?

The app runs NOISE (entries 10:00, 11:00 ... 15:00; 517 trading days of 1,300 over 2021-2026) and CANDACE. App daily P&L could only be rebuilt from `pass_faster/streams_noise_base.csv` and `new_strategies/trades_candace.csv` (32 trades), ending 2026-10-27, so only 24 days overlap the 5m window (the app traded 9 of them). Daily-P&L correlation of the MNQ NY rules with that app series: DQ 0.28-0.38, DQ+EMA50 0.55 (15 days), MZ proxy 0.18-0.40, QX -0.01-0.01, DEY midline -0.19, DEY top line 0.17-0.33. These correlations are meaningless on 24 days. What can be said: all NY ORB rules fire between 09:45 and 12:00 on nearly every day, i.e. on 15 of the 24 days where the app had no trade, but this is the same window and market as NOISE's 10:00/11:00 entries and CANDACE's 09:45-10:30 sweeps, so they add trades in days, not in hours, and since every MNQ NY variant is flat to negative here, adding them would add cost without an edge. QX and DEY midline trade only ~10 days of 24 (rarely).

## 5. Verdict (UNVERIFIED)

1. No NY NQ rule is supported: none has PF clearly above 1 on 47 trades, and the headline claims (50% win, 81% win) are not reproduced; samples are too small to say they are false.
2. The one idea with measured support is the jHEXI Asia 18:00 range break on MGC (midpoint stop, 2R, flat 01:00): positive in 1h proxy and in the 70-day 5m test, OOS better than IS. It is a thin edge (PF about 1.2), 4 nights/week, long trade count, and only Yahoo unrolled data. Per the project rules (Databento MGC.v.0, 1m bars, pick 2019-2023 / judge 2024-2026) it needs that proper test, with the TP value (2.0 vs 2.2R), 30m vs 60m range and the Sunday/Friday exclusion decided on the earlier years only. Nothing should enter the app on this evidence.
3. Next step if wanted: ask the user whether to run the jHEXI rule on Databento MGC.v.0 1m data (agent job). No app code changed, nothing committed.

## 6. Prop-firm rule sets from the researcher (yt_bt2.py, yt_results2.csv)

A) London breakout (mql5 777540): range 20:00-03:00 or 00:00-03:00 ET, OCO stop orders at 03:00 (same-bar double trigger counted as a loss), stop = opposite side capped 0.6% of price, 2.5R, BE at 1.5R (applied from the next bar), skip if range < 0.30% or > 1.60% of price, flat 16:00 (1h) / 16:40 (5m). B) Zarattini first-candle ORB: direction of the 09:30 5m candle, enter 09:35 open, stop at the candle extreme, 10R (negative control) and 2R. With one trade/day the "daily lock after +1R" changes nothing, so it is not a separate row. C) MFM ICT sweep: not coded (4H FVG, swing sweep, inverse FVG/CISD = discretionary; overlaps CANDACE).

| Sym | Strategy | n | win% | PF | net $/micro | maxDD $ | IS n / PF / net$ | OOS n / win% / PF / net$ / DD$ |
|---|---|---|---|---|---|---|---|---|
| MGC | A London brk 20:00-03:00 2.5R BE1.5 [1h 2.4y] | 486 | 39.7 | 1.0 | -228 | 6949 | 327 / 0.94 / -1818 | 159 / 39.6 / 1.07 / +1591 / 4229 |
| MGC | A London brk 20:00-03:00 2.5R BE1.5 [5m 70d] | 36 | 36.1 | 1.01 | +58 | 2593 | 27 / 0.48 / -2269 | 9 / 66.7 / 5.78 / +2327 / 238 |
| MGC | A London brk 00:00-03:00 2.5R BE1.5 [1h 2.4y] | 494 | 34.2 | 0.94 | -3278 | 10394 | 300 / 0.9 / -2805 | 194 / 33.5 / 0.98 / -473 / 5971 |
| MGC | A London brk 00:00-03:00 2.5R BE1.5 [5m 70d] | 47 | 36.2 | 1.12 | +692 | 2231 | 31 / 0.76 / -1042 | 16 / 43.8 / 2.08 / +1734 / 885 |
| MGC | B first-candle ORB rr10 [5m 70d] | 48 | 29.2 | 1.69 | +1648 | 571 | 32 / 1.44 / +745 | 16 / 37.5 / 2.26 / +903 / 269 |
| MGC | B first-candle ORB rr2 [5m 70d] | 48 | 41.7 | 1.4 | +818 | 571 | 32 / 1.11 / +157 | 16 / 43.8 / 2.01 / +661 / 269 |
| MNQ | A London brk 20:00-03:00 2.5R BE1.5 [1h 2.4y] | 474 | 31.4 | 0.94 | -4042 | 8265 | 285 / 0.83 / -6376 | 189 / 34.4 / 1.07 / +2334 / 3726 |
| MNQ | A London brk 20:00-03:00 2.5R BE1.5 [5m 70d] | 43 | 34.9 | 1.01 | +117 | 1988 | 29 / 1.22 / +1142 | 14 / 21.4 / 0.66 / -1025 / 1988 |
| MNQ | A London brk 00:00-03:00 2.5R BE1.5 [1h 2.4y] | 321 | 27.7 | 0.94 | -2763 | 8198 | 166 / 0.76 / -4800 | 155 / 32.3 / 1.09 / +2037 / 4122 |
| MNQ | A London brk 00:00-03:00 2.5R BE1.5 [5m 70d] | 43 | 41.9 | 1.59 | +3781 | 2125 | 27 / 1.54 / +2137 | 16 / 43.8 / 1.68 / +1643 / 2125 |
| MNQ | B first-candle ORB rr10 [5m 70d] | 47 | 25.5 | 1.22 | +1349 | 2580 | 31 / 1.78 / +2403 | 16 / 18.8 / 0.65 / -1054 / 2580 |
| MNQ | B first-candle ORB rr2 [5m 70d] | 47 | 36.2 | 1.08 | +430 | 1924 | 31 / 1.11 / +328 | 16 / 31.2 / 1.04 / +102 / 1924 |

Findings (UNVERIFIED, Yahoo). A on MGC does NOT reproduce the seller's PF 1.38 / 49% winners: 2.4 years, 486 trades, win 40%, PF 1.00, -$228, max DD $6.9k; IS PF 0.94, OOS PF 1.07. The 00:00-03:00 range is worse on 1h (PF 0.94, -$3.3k). 5m 70-day runs look positive (PF 1.0-1.1, OOS 9-16 trades PF 2-6) but IS is negative, so that is noise. A on MNQ is PF 0.94 on 1h in both ranges. B: the Zarattini rule is a positive "control" here on 70 days (MGC PF 1.4-1.7, MNQ PF 1.1-1.2) only because the sample is 47 trades; paper says NQ +0.002R. MNQ 10R flips negative OOS (PF 0.65). Consistency overlay (daily lock about 38% of target = $475 at 1 micro): MNQ B has one day worth 182-234% of the whole net (4 days above $475), so it would fail a 40% rule; MGC B rr2 largest day 38% of net. Nothing here is a candidate for the app.
