"""Supplement (proxy): frozen IBS rule on Yahoo DAILY Globex-day bars (open -> close, protective stop sm x prior range checked vs the day's extreme: pessimistic stop-first).
NQ: th .20 long only sm .5 ; GC: th .25 long only sm .5 (frozen from the 60m pick). Costs as repo. Not the same clock as the 60m rule (Globex day, not 09:00-16:00 ET)."""
import pandas as pd, numpy as np, json, os
H = os.path.dirname(os.path.abspath(__file__)) + "/../data/"
out = {}
for mkt, th, mult, cost in (("NQ", .20, 2.0, 1 + 2 * .25 * 2.0 * 1), ("GC", .25, 10.0, 1.6 + 2 * .1 * 10.0)):
    d = pd.read_csv(H + f"{mkt}_1d.csv", index_col=0, parse_dates=True)[["Open", "High", "Low", "Close"]].dropna()
    pr = d.High.shift(1) - d.Low.shift(1); ibs = (d.Close.shift(1) - d.Low.shift(1)) / pr
    sig = (ibs < th) & (pr > 0); t = d[sig].copy(); pr = pr[sig]
    stop = t.Open - 0.5 * pr; hit = t.Low <= stop
    pnl = np.where(hit, stop - t.Open, t.Close - t.Open) * mult - cost
    t["net"] = pnl
    for name, a, b in (("2000-2012", "2000", "2012"), ("2013-2021", "2013", "2021"), ("2021-10..2024-07", "2021-10", "2024-07-14"), ("2024-07..2026-12", "2024-07-15", "2026-12-31")):
        g = t.loc[a:b].net
        if len(g): out[f"{mkt} {name}"] = dict(n=len(g), win=round(100 * (g > 0).mean(), 1), pf=round(g[g > 0].sum() / max(-g[g < 0].sum(), 1e-9), 2), exp=round(g.mean(), 1))
for k, v in out.items(): print(k, v)
json.dump(out, open(H + "ibs_daily_out.json", "w"))
