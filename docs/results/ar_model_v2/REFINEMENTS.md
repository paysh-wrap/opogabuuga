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
| Plan | Micros | Risk cap $ |
|---|---|---|
| 25K Pro / Flex / Daily | 1 | 250 |
| 50K Pro / Flex | 2 | 600 |
| 100K Pro / Flex | 3 | 900 |
| 150K Pro / Flex | 4 | 1350 |

## Not built
- Take-profit at the nearest key level (target stays 2R).

## His prop-firm management
EOD-trailing accounts (ours): normal management. Intraday-trailing until buffer: 20 pt stop / 25 pt target, fast break-even (not built).

## To use it
Paste the new pine/Paytience_OrderFlow.pine on a 5-MINUTE MNQ1!/MGC1! chart (TradingView Premium+ for real footprint), recreate the alerts, delete the old 1-minute ones. The Pine script has NOT been compiled in TradingView.
