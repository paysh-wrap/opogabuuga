"""MGC NOISE on its OWN Lucid Pro EVAL account (no MNQ), old Databento stream session15 N5_MGC.csv (MGC.v.0, $250 stop). Simulated.
Same simulator + patches as db_addon.py (imported); MNQ streams emptied; MGC fixed micros, all account checks apply. Run: python scripts/db_mgc_own.py"""
import json, os, sys
sys.argv = [sys.argv[0]]
import importlib.util
spec = importlib.util.spec_from_file_location("dba", os.path.join(os.path.dirname(os.path.abspath(__file__)), "db_addon.py"))
src = open(spec.origin).read().split("S = load_sim()")[0]          # reuse setup + load_sim only
ns = {"__file__": spec.origin}; exec(compile(src, spec.origin, "exec"), ns)
PLANS = {25: (25000., 1250., 1000., 26100., 25100., 600., 500.), 50: (50000., 3000., 2000., 52100., 50100., 1200., 1000.),
         100: (100000., 6000., 3000., 103100., 100100., 1800., 1500.), 150: (150000., 9000., 4500., 154600., 150100., 2700., 2250.)}
out = {}
for k, P in PLANS.items():
    S = ns["load_sim"]()
    S.SIZE, S.TARGET, S.MLL, S.LOCK_TRIG, S.LOCK_LVL, S.DLL0, S.CAP_TRADE = P; S.CONS = 40.0; S.DSTOP = 0.38 * S.TARGET
    e0 = S.noise_df(100, 100, 3, False); S._cache[("N", 100, 100, 3, False)] = e0.iloc[0:0]   # no MNQ NOISE
    for q in range(1, {25: 2, 50: 4, 100: 6, 150: 8}[k] + 1):
        e = S.evaluate(S.mk(stop=100, N=1, nc=0, brake=None, mgc=q))
        r = {w: {x: (round(e[w][x], 1) if isinstance(e[w][x], float) else e[w][x]) for x in ("pass", "stuck", "run", "med")} for w in ("ALL", "PICK", "JUDGE")}
        r["profit"] = round(e["static"]["profit"]); out[f"{k}K MGC x{q}"] = r
        print(f"{k}K x{q}", json.dumps(r), flush=True)
json.dump(out, open(os.path.dirname(os.path.abspath(__file__)) + "/../db_mgc_own.json", "w"), indent=1)
