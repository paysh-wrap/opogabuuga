"""MGC add-on on Lucid Pro 100K fast pass, 30-day Yahoo test (research only, simulated). Run: PYTHONPATH=/home/user/opogabuuga/backend:scripts python scripts/addon.py
Streams per micro from the app engines (noise.py, candace_ict.py) via noise_candace.py helpers; sizes: MNQ NOISE 3 / CANDACE 3 (fast-pass full size, cushion brakes
not applied: cushion stays > $1,000 in 30 days unless noted), MGC 1 + 1. Day P&L = sum; EOD balance path vs trailing EOD MLL ($3,000) and day stop 38% of $6,000 target."""
import json
from lib import *
from noise_candace import noise_run, candace_run
def mk(sym):
    if sym == "MGC":
        n, _ = noise_run("MGC", 250, None, False, 10)
        c, _ = candace_run("MGC", dict(ny_max_stop_pts=6, ny_max_hold_minutes=30, ny_window="08:20-11:00", gap_level_tol_pts=0.7))
    else:
        n, _ = noise_run("MNQ", 100, (100, 10), True, 10)
        c, _ = candace_run("MNQ", dict(ny_max_stop_pts=40, ny_max_hold_minutes=15, ny_window="09:00-10:00", gap_level_tol_pts=5))
    return n, c
S = {s: mk(s) for s in ("MNQ", "MGC")}
out = {}
for s in S:
    for nm, tr in zip(("NOISE", "CANDACE"), S[s]): out[f"{s} {nm}"] = stats([t["usd"] for t in tr])
def day_pnl(parts):
    d = {}
    for tr, q in parts:
        for t in tr: d[t["day"]] = d.get(t["day"], 0) + t["usd"] * q
    return d
DAY_STOP = 0.38 * 6000; MLL = 3000.0
def run(parts):
    d = day_pnl(parts); days = sorted(d); bal = 0.0; peak = 0.0; mdd = 0.0; worst = min(d.values()); capped = 0
    for k in days:
        bal += d[k]; peak = max(peak, bal); mdd = max(mdd, peak - bal)
        capped += d[k] > DAY_STOP
    return dict(days=len(days), net=round(bal, 1), worst_day=round(worst, 1), best_day=round(max(d.values()), 1), max_eod_drawdown=round(mdd, 1),
                days_over_day_stop=int(capped), mll_breach=bool(mdd >= MLL), best_day_share_pct=round(100 * max(d.values()) / bal, 1) if bal > 0 else None)
A = [(S["MNQ"][0], 3), (S["MNQ"][1], 3)]
B = A + [(S["MGC"][0], 1), (S["MGC"][1], 1)]
out["A MNQ only"] = run(A); out["B MNQ + MGC add-on"] = run(B); out["MGC add-on alone"] = run(B[2:])
json.dump(out, open("results.json", "w"), indent=1); print(json.dumps(out, indent=1))
