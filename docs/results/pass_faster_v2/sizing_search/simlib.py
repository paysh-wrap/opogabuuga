"""Calibrated stream-only simulator for the sizing search (research only).
days.pkl (1-minute MNQ bars) is gone, so sim150.py (pass_fastest) is loaded from source with its data hooks patched:
  * DATES   = business days 2021-10-21..2026-10-30 minus NYSE holidays (the original came from the bar file)
  * OPEN[d][k] (only used by the min-stop-% check) = interpolated MNQ price from the CANDACE entry prices
  * NOISE streams = the per-trade csvs already in the repo (stop 250 l100/l80, stop 100 l100); stop 75 is DERIVED from the stop-100 stream by
    truncation (mae >= 75 -> loss -74.5, exit bar unchanged, no extra re-entries)  => 25K / 50K rows are APPROXIMATE
Account logic (EOD MLL + lock, DLL + LucidScale, C40 + 38 % day stop, kill distance, room check, D57 shrink, one position) is sim150.py unchanged.
Extra knobs patched in (defaults = old behaviour): nbands/cbands, cgrow (as final_search), dlall, and new:
  nsteps   NOISE cushion ladder [(cush$, micros)]  -> q = min(q, micros) when cushion < cush$ (same as nbands but absolute $)
  nfront   (frac_of_target, micros): NOISE capped at `micros` once profit >= frac*TARGET  (front-load then protect)
  ccap     CANDACE/NOISE max micros so one stopped-out-free good day cannot breach day stop: no (kept in sizing space instead)
  clock    day lock also for CANDACE: dlall
"""
import sys, os, types, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.abspath(os.path.join(HERE, "..", ".."))
PF = R + "/pass_fastest"
SCR = HERE
MLLS = {25: 1000., 50: 2000., 100: 3000., 150: 4500.}
PLANS = {25: (25000., 1250., 1000., 26100., 25100., 600., 500.), 50: (50000., 3000., 2000., 52100., 50100., 1200., 1000.),
         100: (100000., 6000., 3000., 103100., 100100., 1800., 1500.), 150: (150000., 9000., 4500., 154600., 150100., 2700., 2250.)}


def holidays():
    from dateutil.easter import easter
    out = set()
    for y in range(2021, 2027):
        def nth(m, wd, n):
            d = dt.date(y, m, 1); c = 0
            while True:
                if d.weekday() == wd:
                    c += 1
                    if c == n: return d
                d += dt.timedelta(1)
        last_mon_may = max(d for d in (dt.date(y, 5, i) for i in range(25, 32)) if d.weekday() == 0)
        for d in (dt.date(y, 1, 1), nth(1, 0, 3), nth(2, 0, 3), easter(y) - dt.timedelta(2), last_mon_may, dt.date(y, 6, 19), dt.date(y, 7, 4),
                  nth(9, 0, 1), nth(11, 3, 4), dt.date(y, 12, 25)):
            if d.weekday() == 5: d -= dt.timedelta(1)
            if d.weekday() == 6: d += dt.timedelta(1)
            out.add(d.strftime("%Y-%m-%d"))
    return out


def derive_stop75():
    for l in (100, 80):
        src = f"{SCR}/streams/noise_s100_l100_m3_x.csv"; out = f"{SCR}/streams/noise_s75_l{l}_m3_x.csv"
        if os.path.exists(out): continue
        d = pd.read_csv(src)
        hit = d.mae >= 75.0
        d.loc[hit, "pnl"] = np.minimum(d.loc[hit, "pnl"], -74.5); d["risk"] = 75.0
        d.to_csv(out, index=False)


PATCH_DATA = [
    ('_D, _E = pickle.load(open(PKL, "rb"))\nALL_DATES = [d for d, _a in _D]\nOPEN = {d: a["open"] for d, a in _D}\n',
     'ALL_DATES = list(_SYN_DATES)\nOPEN = _SYN_OPEN\n'),
    ('del _D, _E\n', ''),
]
KNOBS = [
    ('fade=False, nc=0, cwin=1000, ng=0,', 'fade=False, nc=0, cwin=1000, ng=0, nbands=(), cbands=(), cgrow=None, dlall=False, nsteps=(), nfront=None, csteps=(), dlcut=None, gsteps=(),'),
    ('                if bb is not None and cush / MLL < bb: q = min(q, bc)\n',
     '                if bb is not None and cush / MLL < bb: q = min(q, bc)\n'
     '                for fb_, fn_ in c["nbands"]:\n'
     '                    if cush / MLL < fb_: q = min(q, fn_)\n'
     '                for fb_, fn_ in c["nsteps"]:\n'
     '                    if cush < fb_: q = min(q, fn_)\n'
     '                if c["nfront"] and (bal - SIZE) >= c["nfront"][0] * TARGET: q = min(q, c["nfront"][1])\n'),
    ('                q = nc if kind == KC else ng\n',
     '                q = nc if kind == KC else ng\n'
     '                if kind == KC and c["cgrow"]:\n'
     '                    ex_ = int((bal - floor) // c["cgrow"][0]) - 1\n'
     '                    if ex_ > 0: q = min(c["cgrow"][1], nc + ex_)\n'
     '                if kind == KC:\n'
     '                    for fb_, fn_ in c["cbands"]:\n'
     '                        if (bal - floor) / MLL < fb_: q = min(q, fn_)\n'
     '                    for fb_, fn_ in c["csteps"]:\n'
     '                        if (bal - floor) < fb_: q = min(q, fn_)\n'
     '                    if c["nfront"] and (bal - SIZE) >= c["nfront"][0] * TARGET and len(c["nfront"]) > 2: q = min(q, c["nfront"][2])\n'
     '                if kind == KG:\n'
     '                    for fb_, fn_ in c["gsteps"]:\n'
     '                        if (bal - floor) < fb_: q = min(q, fn_)\n'),
    ('                per = b * 2.0 + 2.0 if kind == KC else b * 2.0 + 2.0\n',
     '                if c["dlall"] and (lockday or (dlk and today > 0 and rem0 > 0 and today >= dlk * rem0)):\n'
     '                    if not lockday: lockday = True; dlkd += 1\n'
     '                    continue\n'
     '                per = b * 2.0 + 2.0 if kind == KC else b * 2.0 + 2.0\n'),
]


class _Px:
    def __init__(self, p): self.p = p
    def __getitem__(self, k): return self.p


class _SynOpen(dict):
    def __init__(self):
        c = pd.read_csv(R + "/pass_faster_c125/streams_candace_base.csv")
        s = c.groupby("day").entry.mean(); s.index = pd.to_datetime(s.index)
        self.s = s
        idx = pd.bdate_range("2021-10-01", "2026-11-05")
        self.px = s.reindex(idx.union(s.index)).interpolate(limit_direction="both").reindex(idx)
    def __getitem__(self, d): return _Px(float(self.px[pd.Timestamp(d)]))


def load_sim():
    derive_stop75()
    src = open(PF + "/sim150.py").read()
    src = src.replace('SCR = "/tmp/claude-0/-home-user-opogabuuga/a242e4b9-b41b-5028-bba9-c21e825f6a98/scratchpad/pf150k"', f'SCR = {SCR!r}')
    for a, b in PATCH_DATA + KNOBS:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    hol = holidays()
    dates = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2021-09-01", "2026-11-05") if d.strftime("%Y-%m-%d") not in hol]
    m = types.ModuleType("simv2"); m.__file__ = PF + "/sim150.py"
    m.__dict__["_SYN_DATES"] = dates; m.__dict__["_SYN_OPEN"] = _SynOpen()
    exec(compile(src, m.__file__, "exec"), m.__dict__)
    g = pd.read_csv(SCR + "/streams/late_app.csv"); g["ptsB"] = g.pts
    m.gala_df = lambda: g[(g.day >= m.WIN["ALL"][0]) & (g.day <= m.WIN["ALL"][1])]
    return m


_S = {}


def sim(k, cons=(40.0, 0.38)):
    if (k, cons) not in _S:
        S = load_sim()
        S.SIZE, S.TARGET, S.MLL, S.LOCK_TRIG, S.LOCK_LVL, S.DLL0, S.CAP_TRADE = PLANS[k]
        S.CONS, ds = cons; S.DSTOP = ds * S.TARGET
        _S[(k, cons)] = S
    return _S[(k, cons)]


def cfg(k, stop, N, nc, nb=(), cb=(), grow=None, dlock=None, lock=100, taper=None, **x):
    f = lambda bands: tuple((d / MLLS[k], m) for d, m in bands)
    c = dict(stop=stop, N=N, nc=nc, nbands=f(nb), cbands=f(cb), taper=taper, grow=grow, dlock=dlock, cwin=1000, lock=lock, brake=None)
    c.update(x); return c


BUILT = {150: dict(stop=100, N=5, nc=5, nb=((2250, 2), (1500, 1)), cb=((2700, 4), (1500, 1)), grow=(500., 6), dlock=0.7, cgrow=(1500, 6)),
         100: dict(stop=100, N=3, nc=3, nb=((1000, 2),), cb=((600, 2),), dlock=0.5),
         50: dict(stop=75, N=2, nc=4, nb=((667, 1),), cb=((1000, 3),), dlock=0.4, lock=80),
         25: dict(stop=75, N=1, nc=2, cb=((333, 1),))}
DOCUMENTED = {150: (74.4, 80), 100: (71.4, 87), 50: (66.3, 61), 25: (61.8, 56.5)}


def ev(k, p, cons=(40.0, 0.38)):
    S = sim(k, cons); e = S.evaluate(S.mk(**cfg(k, **p)))
    r = {w: {x: e[w][x] for x in ("pass", "stuck", "p30", "p45", "p60", "p90", "med", "p75")} for w in ("ALL", "PICK", "JUDGE")}
    r["profit"] = e["static"]["profit"]; r["dsh_pass_share"] = e["dsh_pass_share"]
    return r

if __name__ == "__main__":
    S = sim(100); print(len(S.DATES), S.DATES[0], S.DATES[-1], S.L, S.J0, S.P1)
    for k in (25, 50, 100, 150):
        r = ev(k, BUILT[k]); a = r["ALL"]
        print(k, "ALL pass %.1f med %s p45 %.1f p60 %.1f | JUDGE %.1f p60 %.1f | doc %s" % (a["pass"], a["med"], a["p45"], a["p60"], r["JUDGE"]["pass"], r["JUDGE"]["p60"], DOCUMENTED[k]), flush=True)
