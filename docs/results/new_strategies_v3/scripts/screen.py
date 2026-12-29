"""Screen: pick on the oldest half, freeze the best config by pick PF (n>=40, PF>1), judge on the newest half. Writes screen_out.json + trades_*.csv"""
import sys, json, pandas as pd, numpy as np
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import engine as E
OUT = E.HERE + "/../"
res = {}
for mkt in ("NQ", "GC"):
    D, S = E.load(mkt)
    D = [d for d in D if d <= "2026-10-30"]
    warm = D[25]; d1 = D[-1]
    ds = [d for d in D if d >= warm]; mid = ds[len(ds) // 2]
    mpick = (pd.Timestamp(mid) - pd.Timestamp(warm)).days / 30.44; mjud = (pd.Timestamp(d1) - pd.Timestamp(mid)).days / 30.44
    print(mkt, "sessions", len(D), "warm", warm, "mid", mid, "end", d1, "months pick %.1f judge %.1f" % (mpick, mjud))
    for cand, (fn, grid) in E.GRID.items():
        rows = []
        for gi, p in enumerate(grid):
            tp = E.trades(mkt, cand, p, D, S, warm, mid); tj = E.trades(mkt, cand, p, D, S, str((pd.Timestamp(mid) + pd.Timedelta(days=1)).date()), d1)
            sp, sj = E.stats(tp, mpick), E.stats(tj, mjud)
            rows.append(dict(cfg=p, pick=sp, judge=sj, gi=gi))
        ok = [r for r in rows if r["pick"]["n"] >= 40 and r["pick"]["pf"] > 1.0]
        best = max(ok, key=lambda r: r["pick"]["pf"]) if ok else None
        fb = max(rows, key=lambda r: (r["pick"]["pf"] if r["pick"]["n"] >= 40 else -1))
        res[f"{cand}|{mkt}"] = dict(rows=rows, frozen=(best["gi"] if best else None), best_by_pick_any=fb["gi"], mid=mid, warm=warm, end=d1, mpick=mpick, mjud=mjud)
        if best is not None:
            fr = best
            tj = E.trades(mkt, cand, fr["cfg"], D, S, warm, d1); tj.to_csv(OUT + f"data/trades_{cand}_{mkt}.csv", index=False)
        print(f"{cand:6s}{mkt}: configs {len(rows)}, pass-pick {len(ok)}; frozen:", (best["cfg"], "pick", {k: round(v, 2) for k, v in best["pick"].items()}, "JUDGE", {k: round(v, 2) for k, v in best["judge"].items()}) if best else "none")
json.dump(res, open(OUT + "data/screen_out.json", "w"), default=float, indent=0)
