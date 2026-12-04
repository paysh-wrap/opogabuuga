import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, legsim as LS
OUT = E.HERE + "/../data/"
scr = json.load(open(OUT + "screen_out.json"))
MID = "2025-09-29"; START = "2024-07-16"; END = "2026-10-30"
cands = [(c.split("|")[0], c.split("|")[1]) for c, v in scr.items() if v["frozen"] is not None]
res = {}
# 1) reproduce built rows (full 5-year rolling starts) with leg off
for k in (150, 100):
    S = LS.load_sim(k); c = LS.mkcfg(S, k)
    days = S.build_days(c); r = S.roll(c, days)
    o, n, sl = S.window_view(r, "ALL"); sm = S.summ(o, n)
    print(f"REPRO {k}K built: pass {sm['pass']:.1f}% median {sm['med']} P60 {sm['p60']:.1f}", flush=True)
    res[f"repro{k}"] = sm
    base = {w: LS.window_stats(S, r, a, b) for w, (a, b) in dict(ALL=(START, END), PICKh=(START, MID), JUDGEh=("2025-09-30", END)).items()}
    res[f"base{k}"] = base
    print(" base (starts from leg-data start)", {w: (round(v['pass_full'], 1), round(v['p60_full'], 1), v['med'], v['n']) for w, v in base.items()}, flush=True)
    for cand, mkt in cands:
        tr = pd.read_csv(OUT + f"trades_{cand}_{mkt}.csv")
        for mode in ("end", "start"):
            S.LEGEV[f"{cand}{mkt}{mode}"] = LS.leg_events(tr, mode)
            cl = LS.mkcfg(S, k, leg=f"{cand}{mkt}{mode}")
            rl = S.roll(cl, S.build_days(cl))
            res[f"{cand}|{mkt}|{k}|{mode}"] = {w: LS.window_stats(S, rl, a, b) for w, (a, b) in dict(ALL=(START, END), PICKh=(START, MID), JUDGEh=("2025-09-30", END)).items()}
            # paired flips
            sl = np.array([i for i, d in enumerate(S.DATES) if START <= d <= END])
            pb = r["out"][sl] == S.OUT_PASS; pl = rl["out"][sl] == S.OUT_PASS
            res[f"{cand}|{mkt}|{k}|{mode}"]["flips"] = dict(gain=int((~pb & pl).sum()), loss=int((pb & ~pl).sum()))
            v = res[f"{cand}|{mkt}|{k}|{mode}"]["JUDGEh"]; b0 = base["JUDGEh"]
            print(f" {cand}-{mkt} {k}K leg[{mode}] JUDGEh pass_full {v['pass_full']:.1f} (base {b0['pass_full']:.1f}) p60 {v['p60_full']:.1f} (base {b0['p60_full']:.1f}) | ALL pass {res[f'{cand}|{mkt}|{k}|{mode}']['ALL']['pass_full']:.1f} vs {base['ALL']['pass_full']:.1f}, p60 {res[f'{cand}|{mkt}|{k}|{mode}']['ALL']['p60_full']:.1f} vs {base['ALL']['p60_full']:.1f}", flush=True)
json.dump(res, open(OUT + "sim_out.json", "w"), default=float, indent=0)
