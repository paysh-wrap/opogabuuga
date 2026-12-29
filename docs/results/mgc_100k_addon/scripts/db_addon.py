"""MGC add-on on the Lucid Pro 100K fast pass, OLD Databento streams (research only, simulated).
Reuses the exact pass_fastest sim (sim150.py + brake150 bands + final_search patches) and the committed Databento trade streams:
  MNQ NOISE  pass_faster_v2/sizing_search/streams/noise_s100_l100_m3_x.csv  (MNQ.v.0, $100 stop, lock 100, Mondays off)
  MNQ CANDACE pass_faster_c125/streams_candace_base.csv                    (MNQ.v.0)
  MGC NOISE  session15/out/streams/N5_MGC.csv                              (MGC.v.0, $250 stop = mgc_noise_candace_cfg.noise)
The lost days.pkl only gave the trading-day list and bar opens; rebuilt here: NYSE trading days (holidays lib) and the entry price of a NOISE
trade = that day's CANDACE entry or the nearest day's (only used by the D57 shrink 0.2 % floor). No Databento MGC CANDACE stream exists -> B adds
MGC NOISE 1 micro only. MGC = second position (own instrument, one at a time), fixed 1 micro, checked against the SAME account room / DLL / day stop
/ kill switch; an account bust or DLL hit ends both. Run: python scripts/db_addon.py"""
import sys, os, types, pickle, json, math
import numpy as np, pandas as pd, holidays
R = "/home/user/opogabuuga/docs/results"; PF = R + "/pass_fastest"; SCR = "/tmp/claude-0/s/798524263144/scratchpad/dbsim"
os.makedirs(SCR + "/streams", exist_ok=True)
# ---- rebuild days.pkl: trading days + per-day open array (only OPEN[d][ek] is read)
nyse = holidays.financial_holidays("NYSE", years=range(2021, 2027))
dates = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2021-09-01", "2026-10-30") if d not in nyse]
c = pd.read_csv(R + "/pass_faster_c125/streams_candace_base.csv"); px = c.groupby("day").entry.first()
pxs = px.reindex(dates).ffill().bfill()
D = [(d, {"open": np.full(400, float(pxs[d]))}) for d in dates]
PKL = SCR + "/days.pkl"; pickle.dump((D, {}), open(PKL, "wb"))
import shutil; shutil.copy(R + "/pass_faster_v2/sizing_search/streams/noise_s100_l100_m3_x.csv", SCR + "/streams/")
mg = pd.read_csv(R + "/session15/out/streams/N5_MGC.csv")
OLD_PKL = "/tmp/claude-0/-home-user-opogabuuga/a242e4b9-b41b-5028-bba9-c21e825f6a98/scratchpad/data/days.pkl"
OLD_SCR = "/tmp/claude-0/-home-user-opogabuuga/a242e4b9-b41b-5028-bba9-c21e825f6a98/scratchpad/pf150k"
KM = 4
REPS = [  # brake150 + final_search patches (copied), then the MGC add-on
    ('fade=False, nc=0, cwin=1000, ng=0,', 'fade=False, nc=0, cwin=1000, ng=0, nbands=(), cbands=(), cgrow=None, dlall=False, ndow=(), cdow=(), mgc=0,'),
    ('                if bb is not None and cush / MLL < bb: q = min(q, bc)\n',
     '                if bb is not None and cush / MLL < bb: q = min(q, bc)\n                for fb_, fn_ in c["nbands"]:\n                    if cush / MLL < fb_: q = min(q, fn_)\n'),
    ('                q = nc if kind == KC else ng\n',
     '                q = nc if kind == KC else ng\n                if kind == KC:\n                    for fb_, fn_ in c["cbands"]:\n                        if (bal - floor) / MLL < fb_: q = min(q, fn_)\n'),
    # MGC events: own position slot, fixed micros, same account checks (room, DLL, day stop, bust)
    ('            if m_in <= free and not (kind == KN and last == KN):\n                continue\n',
     '            if kind == 4:\n'
     '                if m_in <= freem: continue\n'
     '                left = None\n'
     '                if dll:\n'
     '                    left = dll - (max(0.0, peak_day, today) - today)\n'
     '                    if left <= 0: stop = True; break\n'
     '                lim = bal - floor - kd\n'
     '                if left is not None and left < lim: lim = left\n'
     '                q = c["mgc"]\n'
     '                while q >= 1 and q * cc + mg > lim: q -= 1\n'
     '                if q < 1: continue\n'
     '                pq = q * a; freem = m_out\n'
     '                if q * b >= bal - floor - kd: pq = -(bal - floor - kd); today += pq; bal += pq; return OUT_BUST, s, dsh, dllh, dlkd\n'
     '                if dll and today + pq <= -dll: pq = -dll - today; stop = True; dllh += 1\n'
     '                if today + pq > dstop: pq = dstop - today; stop = True; dsh += 1\n'
     '                today += pq; bal += pq\n'
     '                if today > peak_day: peak_day = today\n'
     '                if bal <= floor + kd: return OUT_BUST, s, dsh, dllh, dlkd\n'
     '                continue\n'
     '            if m_in <= free and not (kind == KN and last == KN):\n                continue\n'),
    ('        today = 0.0; stop = False; peak_day = 0.0; free = -1.0; last = -1; lockday = False\n',
     '        today = 0.0; stop = False; peak_day = 0.0; free = -1.0; last = -1; lockday = False; freem = -1.0\n'),
    ('    for d in by: by[d].sort(key=lambda x: (x[0], x[2]))\n',
     '    if c["mgc"]:\n        for r in MGCDF.itertuples():\n            by.setdefault(r.d, []).append((float(r.ek), float(r.xk) + 0.5, 4, float(r.pnl), float(r.mae), float(r.risk), 0.0))\n'
     '    for d in by: by[d].sort(key=lambda x: (x[0], x[2]))\n'),
    # static profit: count MGC too (own slot)
    ('            if m_in <= free and not (kind == KN and last == KN): continue\n            if kind <= KF:\n',
     '            if kind == 4:\n                eq += c["mgc"] * a; taken += 1\n                if eq > pk: pk = eq\n                if pk - eq > dd: dd = pk - eq\n                continue\n'
     '            if m_in <= free and not (kind == KN and last == KN): continue\n            if kind <= KF:\n'),
]
def load_sim():
    src = open(PF + "/sim150.py").read().replace(OLD_PKL, PKL).replace(OLD_SCR, SCR)
    for a, b in REPS:
        assert src.count(a) == 1, a[:70]
        src = src.replace(a, b)
    m = types.ModuleType("simmgc"); m.__file__ = PF + "/sim150.py"; sys.path.insert(0, PF)
    m.__dict__["MGCDF"] = None
    exec(compile(src, m.__file__, "exec"), m.__dict__)
    w = m.WIN["ALL"]; m.MGCDF = mg[(mg.d >= w[0]) & (mg.d <= w[1])]
    return m
S = load_sim()
S.SIZE, S.TARGET, S.MLL, S.LOCK_TRIG, S.LOCK_LVL, S.DLL0, S.CAP_TRADE = (100000., 6000., 3000., 103100., 100100., 1800., 1500.)
S.CONS = 40.0; S.DSTOP = 0.38 * S.TARGET
M = 3000.
BUILT = dict(stop=100, N=3, nc=3, brake=None, nbands=((1000 / M, 2),), cbands=((600 / M, 2),), dlock=0.5, lock=100, cwin=1000)
# DLL: check the plan yaml value used by the built sim
out = {}
for name, extra in (("A MNQ only", {}), ("B MNQ + MGC NOISE 1", {"mgc": 1})):
    e = S.evaluate(S.mk(**BUILT, **extra))
    out[name] = {w: {k: (round(e[w][k], 1) if isinstance(e[w][k], float) else e[w][k]) for k in ("n", "pass", "stuck", "run", "med", "p60")} for w in ("ALL", "PICK", "JUDGE")}
    out[name]["profit_static"] = round(e["static"]["profit"]); out[name]["chain_med_days"] = e["ch"]["med"]
    print(name, json.dumps(out[name]), flush=True)
# MGC stand-alone per period ($ per micro, incl. costs)
def st(t):
    w = t.pnl > 0; gl = -t.pnl[~w].sum()
    return dict(n=int(len(t)), win=round(100 * w.mean(), 1), pf=round(t.pnl[w].sum() / gl, 2), net=round(t.pnl.sum()), per_trade=round(t.pnl.mean(), 2))
out["MGC NOISE stand-alone"] = {"ALL": st(mg), "2021-23": st(mg[mg.d <= "2023-12-31"]), "2024-26": st(mg[mg.d >= "2024-01-01"])}
print(json.dumps(out["MGC NOISE stand-alone"]))
json.dump(out, open(os.path.dirname(os.path.abspath(__file__)) + "/../db_results.json", "w"), indent=1)
