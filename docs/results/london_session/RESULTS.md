# London session: other Lucid futures (research only, 2026-12-11)

No edge established. Nothing here is built; tradable instruments stay MNQ + MGC (D192) until a backtest passes and the owner approves.

## Lucid approved products (official: support.lucidtrading.com/en/articles/11508978-approved-products-and-commissions)
35 products on CME/CBOT/NYMEX/COMEX; **no Eurex**. Index ES/MES, NQ/MNQ, RTY/M2K, YM/MYM, NKD. FX **full-size only**
(6A 6B 6C 6E 6J 6S 6N, $2.40/side; no M6E/M6B). Energy CL, MCL, QM, NG, QG. Metals GC, MGC ($0.80), SI, SIL, PL, HG. Ags ZS ZC ZW ZL ZM LE HE.
Micros $0.50/side. No official London/overnight restriction found (third-party: flat by 16:45 ET; caps unverified, ask Lucid).

## Evidence
Weak. No peer-reviewed support for London-open / Asian-range breakouts; the only quantified test (Backtrex, EUR/USD spot hourly
2016-2026) lost -28% after costs. Best-supported idea: Breedon & Ranaldo (JMCB 2013) currencies weaken in home-market hours (spot FX).

## Shortlist to backtest (all ET; pick 2019-2023, judge 2024-2026, costs on)
1. 6E Asian-range breakout: range 18:00-02:00, 5-min close beyond it 02:00-04:30, range-width filter 0.5-1.5x 14d avg, skip tier-1
   EUR/USD news, stop opposite side (ATR cap), target 1.75-2.5R, 1 trade/day, flat 05:00, 1 contract. 10-tick stop = $62.50 + $4.80 fees.
2. 6E home-hours drift (Breedon-Ranaldo): 03:00-05:00 sign test, 1 h exit, 1.5x 5-min ATR stop.
3. 6B London-open breakout (only if 1 works; never with a 6E position): range 00:00-03:00, entry 03:00-05:00.
4. MCL 03:00-03:30 opening range, entry to 05:00, 2R, flat 05:00 (thin before 03:00; $1 spread vs $1 RT fees).
Extension: MGC London open with the existing NOISE/CANDACE rules (CANDACE London is OFF by D149; METALS lock applies).

## Data
Databento GLBX.MDP3 ohlcv-1m 2019-2026: 6E.v.0, 6B.v.0, MCL.v.0, MGC.v.0 (volume roll). Databento is locked; alternatives
(unverified): Dukascopy spot ticks (proxy), FirstRate (paid; MGC/MCL), MarketParquet (sample only). Yahoo 1m is too short.

Sources: Lucid help center link above; proptradingvibes.com (unverified); backtrex.com London breakout pages; SNB WP 2011-04
(Breedon & Ranaldo); mql5 blog 777540; firstratedata.com; marketparquet.com; databento.com.
