# D247 — AR Model v2 (Order Flow), 2026-12-25. UNVERIFIED: no proven edge, no real order-flow backtest.

Source: 5 videos by the teacher (watched as sampled frames + full captions; audio not heard).

## Refinements built
- Order: environment → location → path → confirmation.
- Confirmation candle is 5-minute (was 1-minute); entry = next 1-2 candles pull back to its low-volume level and delta agrees.
- Location = ANY of fib 0.705-0.886, outside value, key level (prior RTH, overnight, last week, LVN, VWAP); close beyond 0.886 = invalid.
- Quiet volume is no longer a confirmation.
- Entries 09:30-15:30 ET since D253 (user; was until 11:00, his own habit is about the first 90 minutes); 2 losses in a row stop the day; break-even at +0.5R then 5m candle trail (Pro plans ON).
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

# D253 — second full pass of the 4 h 25 min course, 2026-12-28
Every caption line of the 4-hour course and of his four other videos was read again. Part of the course audio was also
transcribed on this PC and compared (see "Audio check"), and the example sections were viewed as frames. Sizes above are replaced by the table in docs/DECISIONS.md D253.

## Confirmed
Order environment → location → path → footprint, any "no" = pass · fib 0.705-0.886 outside value, a close beyond 0.886
invalidates · compression = no trade · absorption alone is not a signal, it needs the failed push and the delta flip ·
4x diagonal imbalance · stop beyond the absorption · New York morning, about the first 90 minutes · hard daily loss limit.

## Found missing, now built
- **Entry at the flip, not at the 5m close** ("How I Find The BEST Entries With Orderflow", 6:00 and 15:00): level → failure →
  flip, in the pullback of the next candle. Later = same stop, much larger risk = "too late". The script waited for the
  5m close. Now timed on the first finished minute that turns back.
- Price beyond the failed push before the entry = wrong idea, setup cancelled (same video, 7:00 and 15:00).
- Higher timeframes (1:20, 1:31): 4h / 1h structure is sent with each signal and decides A+. As a hard block it cut
  measured profit, so it is a switch, OFF.
- "Outside value AND at the fib" is the better location: used in the A+ grade, not as a new block.

## Audio check (2026-12-28)
The full 4:25:41 audio was transcribed locally (speech-to-text, 45,875 words) and compared with the captions: 96.6 % identical
words, 116 differences in numbers or key words, all spelling ("cell" / "sell", "1" / "one", "0.62" / "0.6 to"). No rule changed.
"Partial", "half off", "scale out" and "runner" never occur as a rule; break-even is said at 3:37:32 (25 points in profit), 3:38:49,
3:47:11 and 3:47:43, trailing (large orders, 5-minute candle, tighter as it moves) between 2:40:52 and 3:48:31.

## Exits on the same signals (100K sizes, day + London, 39 sessions, ESTIMATED delta, costs included)
| Exit | Trades | Net $ | Max drawdown |
|---|---|---|---|
| Live: break-even +0.5R, 5m trail, 2R | 41 | +810 | 308 |
| Break-even +0.5R, no trail | 41 | +822 | 316 |
| No break-even, no trail | 43 | +823 | 841 |
| Break-even +1R, trail | 43 | +417 | 567 |
| Break-even +25 points (gold +5), trail | 43 | +398 | 494 |
| 3R target | 41 | +324 | 367 |
| Half off at 0.5R / 1R / 1.5R | 41 | +541 / +718 / +894 | - |
| His fixed 100-tick target (for accounts with intraday trailing drawdown) | 38 | -616 | 922 |

Half off can only apply to the 18 trades with 2 or more micros. +84 at 1.5R is a few trades: not proven, measured in the Lab, not live.

## Risk options (same signals; reshuffled sessions, +$6,000 before the $3,000 limit)
| Standard / A+ | Micros | Net $ | Max drawdown | Pass, edge as measured | Pass, half the edge | Sessions |
|---|---|---|---|---|---|---|
| 100 / 125 | 1 / 1 | +480 | 185 | 100 % | 76 % | 482 |
| 150 / 200 | 2 / 3 | +797 | 306 | 100 % | 97 % | 286 |
| 175 / 225 (first D253 size) | 2 / 3 | +810 | 308 | 100 % | 96 % | 282 |
| 250 / 325 | 3 / 4 | +1,163 | 580 | 99 % | 85 % | 188 |
| 350 / 450 | 4 / 6 | +1,567 | 853 | 96 % | 72 % | 139 |
| 525 / 675 | 6 / 9 | +2,434 | 1,397 | 87 % | 59 % | 81 |

First D253 size in detail: 41 trades, 16 wins (39 %), average win 119, average loss 44, profit factor 1.74, +0.20 +- 0.17R, 23 of 39
sessions traded, at most 4 trades a day (twice). A+ 3 trades +483, standard 38 trades +327. By month +266 / +546 / -2. Two trades
are 585 of the 810. With no edge at all the live size fails far more often than it passes (11 % / 70 %). UNVERIFIED.

## Known differences left as they are
- Gamma levels (2:08-2:45): needs an outside data source; not guessed.
- Targets: he uses the next key level; the app uses 2R.
- He treats expansion as continuation and rotation as reversal at extremes; the app allows every setup in both.
- The path zones are for NQ only in the course; the app also uses them on gold.
- He states no win rate and no statistics. "A/B/C game" is his execution, not the setup.
- Risk he does show ("How I Pass Prop Accounts With Unrealized Trailing Drawdown"): 1 NQ mini, 80-tick stop ($400) and
  100-tick target, only on accounts whose drawdown follows open profit; about 50 points of stop in the entry video.

## Confirmed by the other four videos
Stop after two losses in a row (he found about 50/50 tilt after three) · stop trading about 90 minutes after the open ·
no chasing · 0-2 trades a day is normal · end-of-day drawdown accounts keep the normal break-even and trail, accounts with
intraday trailing drawdown need quick fixed brackets · consistency comes from removing bad trades, not from more setups.

## Entry timing on the same confirmations (ESTIMATED delta, 1 micro, fees + slippage, stop first inside a minute)
| Entry | 09:30-11:00 | Net $ | 09:30-15:30 | Net $ | Average R |
|---|---|---|---|---|---|
| 5m close (old) | 2 trades | -203 | 9 trades | -290 | -0.24 ± 0.24 |
| Flip on the minute (new) | 14 trades | +276 | 32 trades | +492 | +0.25 ± 0.19 |
| Resting limit order | 31 trades | +444 | 65 trades | +645 | +0.18 ± 0.14 |

By time of entry (flip, 1 micro, before day limits):
| 09:35-11:00 | 11:00-11:30 | 11:30-13:30 | 13:30-15:30 |
|---|---|---|---|
| 14 trades, 4 wins, +276 | 1, 0 wins, -91 | 7, 7 wins, +364 | 10, 1 win, -57 |

With the app's day limits (max 4 a day, stop after 2 losses in a row): until 11:00 13 trades +142 (100K sizes +300); until
15:30 30 trades, 10 wins, +301 (100K sizes +586, worst trade -152, without the two best trades +1). D253 opens 09:30-15:30
on the user's instruction. Seven midday trades carry the difference, so this is not proof.

### Normal and Fast (live since D253): dollars size the trade, MNQ and gold in London
Same 39 sessions (8 weeks), ESTIMATED delta, costs included, 57 trades (1.5 a day), exits unchanged, 100K.

| Mode | Cap, standard / A+ | Most micros | Average micros | Net $ | Max drawdown | Worst day | Pass, edge as measured | Half the edge | No edge | Median sessions |
|---|---|---|---|---|---|---|---|---|---|---|
| Normal (default) | 175 / 225 | 5 | 3.1 | +1,442 | 715 | -329 | 100 % | 78 % | 9 % | 154 |
| Fast (evaluations) | 350 / 450 | 10 | 6.6 | +3,062 | 1,551 | -658 | 91 % | 58 % | 15 % | 69 |
| Fast without the loss steps | 350 / 450 | 10 | 6.6 | +3,062 | 1,551 | -658 | 83 % | 51 % | 15 % | 62 |

Pass = +$6,000 with the end-of-day trailing $3,000 limit, 3,000 reshuffled runs, loss steps and the $500 floor included (net and
drawdown are the plain 39 sessions). Fast passes within 60 sessions (12 weeks) in 38 % of the runs, within 75 in 51 %. MNQ in
London was picked after looking at several variants on the same data, so the real edge is probably smaller. UNVERIFIED.

### Gold in the London session, 03:00-09:30 ET (live since D253; numbers at 1 micro; replay with ESTIMATED delta)
17 sessions with data (Nov 23 - Dec 24), stop after 2 losses in a row.

| Version | Trades | Wins | Net $ | Worst | Without best 2 |
|---|---|---|---|---|---|
| Flip entry, all setups | 17 | 7 | +121 | -59 | -96 |
| Flip entry, first trade of the day only | 11 | 5 | -27 | -59 | -113 |
| Old 5m-close entry | 12 | 6 | +35 | -118 | -174 |

By hour: 03:00-05:00 6 trades -30, 05:00-07:00 3 trades +38, 07:00-09:30 8 trades +112. Average +0.16 +- 0.25R: not
distinguishable from zero. With the day session at 100K sizes and shared day limits: 30 trades +586 becomes 41 trades +803
(London trades +114 of that; early losses also use up the day limits). Later run with the final trade order: +810. On the user's
instruction this is live, with an ON / OFF button on the Order Flow card.

Per market with the flip, 09:30-15:30: MNQ +106 (7) and +331 (12), MGC +55 (13). Morning only: MNQ +356 (8), MGC -80 (6). The
morning total without its two best trades is -116: better than before, not proven. The limit order was not taken: it lost on
gold (-101) and enters without the flip he requires. The two MNQ periods overlap by about a week.

## Replay of the 5m-close rules on stored 1-minute bars (ESTIMATED delta, simplified port, 1 micro, fees + slippage)
| Data | 09:30-11:00 trades | Wins | Net $ | 09:30-15:30 trades | Net $ |
|---|---|---|---|---|---|
| MNQ, 28 days (Nov 10 - Dec 28) | 2 | 1 | +32 | 3 | +54 |
| MGC, 27 days | 1 | 0 | -98 | 6 | -200 |
| MNQ, 22 days (Oct 19 - Nov 17) | 1 | 0 | -106 | 6 | -152 |

Four morning trades in about 50 trading days, net -$172. Too few to prove or disprove anything. The filter that removes
most is the stop width: 15 signals reached it in the morning window, 4 passed (typical MNQ morning stop 86-157 points,
limit 60). Letting the wide ones through was worse overall (MNQ +290 and -841), so the limit stays. A+ setups: at most 1 in the
morning window, before the stop limit. Session 18 on a year of data was also negative for the full four-layer model.
