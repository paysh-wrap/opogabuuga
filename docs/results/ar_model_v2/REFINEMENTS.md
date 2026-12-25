# D247 — AR Model v2 (Order Flow), 2026-12-25. UNVERIFIED: no proven edge, no real order-flow backtest.

Source: 5 videos by the teacher (watched as sampled frames + full captions; audio not heard).

## Refinements built
- Order: environment → location → path → confirmation.
- Confirmation candle is 5-minute (was 1-minute); entry = next 1-2 candles pull back to its low-volume level and delta agrees.
- Location = ANY of fib 0.705-0.886, outside value, key level (prior RTH, overnight, last week, LVN, VWAP); close beyond 0.886 = invalid.
- Quiet volume is no longer a confirmation.
- No new entries after 11:00 ET; 2 losses in a row stop the day; break-even at +0.5R then 5m candle trail (Pro plans ON).
- Removed: AMT+, ATR-zone ("iceberg proxy"), IMRE auction.

## Trades a day
He takes 0-2 (some days none). Cap is 4 across MNQ + MGC; it is never forced, so 2-4 a day is NOT guaranteed.

## Size per trade (micros; a trade whose 1-contract risk exceeds the cap is skipped)
| Plan | Micros | Most one trade loses $ | 2 losses $ | Daily loss limit (Pro) $ |
|---|---|---|---|---|
| 25K | 1 | 112 | 224 | 600 |
| 50K | 2 | 187 | 374 | 1200 |
| 100K | 3 | 281 | 562 | 1800 |
| 150K | 4 | 375 | 750 | 2700 |

D248: Flex has no daily loss limit; same caps. Pine option `entry1m` (off): 5m confirms, a finished 1-minute candle times the entry; live alerts only, untested.

## Not built
- Take-profit at the nearest key level (target stays 2R).

## His prop-firm management
EOD-trailing accounts (ours): normal management. Intraday-trailing until buffer: 20 pt stop / 25 pt target, fast break-even (not built).

## To use it
Paste the new pine/Paytience_OrderFlow.pine on a 5-MINUTE MNQ1!/MGC1! chart (TradingView Premium+ for real footprint), recreate the alerts, delete the old 1-minute ones. The Pine script has NOT been compiled in TradingView.

D252 (user 2026-12-25): the per-trade caps above are the D248 values minus 25 %, rounded down.
