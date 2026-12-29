"""SPRINT mode study (research only). Library: calibrated stream sim + reset-chain (renewal) statistics + Kaplan-Meier + block bootstrap.
Simulator = pass_faster_v2/final_local.py (analyst 1; reproduces built 150K 76.4%/82d and 100K 71.4%/87d exactly) + one extra knob `gsteps`
(late-leg cushion ladder, same as sizing_search/simlib.py) and the D166 late-day stream (sizing_search/streams/late_app.csv) in place of GALA.
Needs the scratch inputs of prep.py (days.pkl + $100-stop NOISE stream) at SCR (see sim150_local.py). No app code / config touched."""
import sys, os, json, types
import numpy as np, pandas as pd
V2 = "/home/user/opogabuuga/docs/results/pass_faster_v2"
sys.path.insert(0, V2)
import final_local as F          # also puts within60 + brake150 on the path
import brake150 as B
import lib as L

PF = F.PF
LATE_CSV = V2 + "/sizing_search/streams/late_app.csv"
GSTEPS = ('                if kind == KG:\n'
          '                    for fb_, fn_ in c["gsteps"]:\n'
          '                        if (bal - floor) < fb_: q = min(q, fn_)\n')


def load_sim():
    src = open(V2 + "/sim150_local.py").read()
    reps = [
        ('fade=False, nc=0, cwin=1000, ng=0,', 'fade=False, nc=0, cwin=1000, ng=0, nbands=(), cbands=(), cgrow=None, dlall=False, ndow=(), cdow=(), gsteps=(),'),
        ('                if bb is not None and cush / MLL < bb: q = min(q, bc)\n',
         '                if bb is not None and cush / MLL < bb: q = min(q, bc)\n'
         '                for fb_, fn_ in c["nbands"]:\n'
         '                    if cush / MLL < fb_: q = min(q, fn_)\n'),
        ('                q = nc if kind == KC else ng\n',
         '                q = nc if kind == KC else ng\n'
         '                if kind == KC and c["cgrow"]:\n'
         '                    ex_ = int((bal - floor) // c["cgrow"][0]) - 1\n'
         '                    if ex_ > 0: q = min(c["cgrow"][1], nc + ex_)\n'
         '                if kind == KC:\n'
         '                    for fb_, fn_ in c["cbands"]:\n'
         '                        if (bal - floor) / MLL < fb_: q = min(q, fn_)\n' + GSTEPS),
        ('                per = b * 2.0 + 2.0 if kind == KC else b * 2.0 + 2.0\n',
         '                if kind == KC and DOWL[di] in c["cdow"]: continue\n'
         '                if c["dlall"] and (lockday or (dlk and today > 0 and rem0 > 0 and today >= dlk * rem0)):\n'
         '                    if not lockday: lockday = True; dlkd += 1\n'
         '                    continue\n'
         '                per = b * 2.0 + 2.0 if kind == KC else b * 2.0 + 2.0\n'),
        ('            if kind <= KF:                                           # NOISE / fade: size table + checks\n',
         '            if kind <= KF and DOWL[di] in c["ndow"]: continue\n'
         '            if kind <= KF:                                           # NOISE / fade: size table + checks\n'),
    ]
    for a, b in reps:
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    m = types.ModuleType("simsprint"); m.__file__ = PF + "/sim150.py"
    exec(compile(src, m.__file__, "exec"), m.__dict__)
    m.DOWL = [m.DOW[d] for d in m.DATES]
    g = pd.read_csv(LATE_CSV); g["ptsB"] = g.pts
    m.gala_df = lambda: g[(g.day >= m.WIN["ALL"][0]) & (g.day <= m.WIN["ALL"][1])]
    return m


B.load_sim = load_sim
MLL = F.MLL
# ---- plan facts (from sim PLANS): per-trade cap = max_trade_risk_usd (50% MLL); NOISE risk $100/micro in the stream
CAP = {25: 500., 50: 1000., 100: 1500., 150: 2250.}
# built rows: 150K/100K exact (final_local.BUILT). 25K/50K = $100-stop PROXY (as run_v2.PROXY): directional only.
BUILT = {150: dict(F.BUILT[150]), 100: dict(F.BUILT[100]),
         50: dict(F.BUILT[50], stop=100, lock=100), 25: dict(F.BUILT[25], stop=100)}
LATE_OPT = {150: (4, 2250), 100: (2, 1000), 50: (2, 667), 25: (1, 333)}      # D166 option sizes (25K inert in the app; shown for completeness)
# fee table: (first eval price E, reset price r). 25K = repo D158 ($116 one-time, $81 reset); others third-party UNVERIFIED (research_notes: list 185/285/370, reset 120/190/255)
FEES = {25: (116., 81.), 50: (185., 120.), 100: (285., 190.), 150: (370., 255.)}


def mkc(k, p):
    return F.cfg(k, **p)


def roll_plan(k, p):
    S = L.sim(k, True)
    c = S.mk(**mkc(k, p))
    return S, S.roll(c)


# ------------------------------------------------------------------ attempt table and reset chains
def attempts(S, r, cut=None):
    """per-start (outcome, sessions) arrays, optionally cut at day index `cut` (accounts that end after it become OPEN)."""
    out = r["out"].copy(); ses = r["ses"].astype(np.int64).copy()
    n = S.L
    if cut is not None:
        n = cut + 1
        end = np.arange(S.L) + ses - 1
        m = (end > cut) & (np.arange(S.L) <= cut)
        out[m] = S.OUT_OPEN; ses[m] = (cut - np.arange(S.L) + 1)[m]
        out = out[:n]; ses = ses[:n]
    return out, ses, n


def chains(S, out, ses, n):
    """immediate restart after bust/stuck on the next trading day. returns per start: days (to first pass, or lower bound), fails (completed
    failed attempts before the pass / so far), event (1 = passed)."""
    P = S.OUT_PASS; ST = (S.OUT_STUCK, S.OUT_BUST)
    d = np.zeros(n); f = np.zeros(n); ev = np.zeros(n, dtype=bool)
    for s in range(n - 1, -1, -1):
        o, k = out[s], int(ses[s])
        if o == P: d[s] = k; f[s] = 0; ev[s] = True
        elif o in ST:
            nx = s + k
            if nx < n: d[s] = k + d[nx]; f[s] = 1 + f[nx]; ev[s] = ev[nx]
            else: d[s] = k; f[s] = 1; ev[s] = False
        else: d[s] = k; f[s] = 0; ev[s] = False             # still running at the end of data: censored
    return d, f, ev


def km_curve(t, e):
    """Kaplan-Meier survival at the distinct event times. t, e arrays (e=1 event, 0 censored). returns (times, S after each)."""
    o = np.argsort(t, kind="stable"); t = t[o]; e = e[o]
    ut, idx = np.unique(t, return_index=True)
    n = len(t); surv = 1.0; S = []; T = []
    ev_cnt = np.add.reduceat(e.astype(float), idx)
    cnt = np.diff(np.append(idx, n))
    at_risk = n - idx
    for u, d_, r_ in zip(ut, ev_cnt, at_risk):
        if d_ > 0: surv *= 1 - d_ / r_; T.append(u); S.append(surv)
    return np.array(T), np.array(S)


def km_rmst(t, e, cap):
    """restricted mean of time to event up to `cap` = integral of KM survival"""
    T, S = km_curve(t, e)
    if len(T) == 0: return float(cap)
    T = np.minimum(T, cap); keep = np.append(T[:-1] < cap, True) if False else np.ones(len(T), bool)
    grid = np.concatenate([[0.0], T[T < cap], [cap]]); Sv = np.concatenate([[1.0], S[T < cap]])
    return float(np.sum(np.diff(grid) * Sv))


def km_cdf(t, e, x):
    T, S = km_curve(t, e)
    j = np.searchsorted(T, x, side="right") - 1
    return float(1 - (S[j] if j >= 0 else 1.0))


def chain_stats(S, r, win, cap_days=250):
    """win in ALL / PICK / JUDGE.  PICK: starts 2021-10..2023-12 and the data is cut at 2023-12-31 (no look-ahead into the judge window)."""
    cut = S.P1 if win == "PICK" else None
    out, ses, n = attempts(S, r, cut)
    d, f, ev = chains(S, out, ses, n)
    lo, hi = (S.J0, n) if win == "JUDGE" else (0, n)
    dd, ff, ee = d[lo:hi], f[lo:hi], ev[lo:hi]
    # attempts A = fails + 1 at the pass; censored => A >= fails+1 (current attempt unresolved) -> censor at fails+0.5
    aT = np.where(ee, ff + 1.0, ff + 0.5)
    mean_att = km_rmst(aT, ee.astype(int), 40.0)
    res = dict(n=int(hi - lo), cens=float(100 * (1 - ee.mean())),
               exp_days=km_rmst(dd, ee.astype(int), cap_days),
               p20=100 * km_cdf(dd, ee.astype(int), 20), p45=100 * km_cdf(dd, ee.astype(int), 45), p60=100 * km_cdf(dd, ee.astype(int), 60),
               exp_att=mean_att)
    T, Sv = km_curve(dd, ee.astype(int))
    res["med_days"] = float(T[np.argmax(Sv <= 0.5)]) if (Sv <= 0.5).any() else None
    res["mean_resolved_days"] = float(dd[ee].mean()) if ee.any() else None
    return res, (dd, ee.astype(int), aT)


def single_stats(S, r, win):
    cut = S.P1 if win == "PICK" else None
    out, ses, n = attempts(S, r, cut)
    lo = S.J0 if win == "JUDGE" else 0
    o, k = out[lo:], ses[lo:]
    p = o == S.OUT_PASS
    res = dict(n=len(o), pas=100 * p.mean())
    for T in (10, 20, 45, 60): res[f"p{T}"] = 100 * (p & (k <= T)).mean()
    res["med"] = float(np.median(k[p])) if p.any() else None
    return res


def cost(att, k, mult=1.0):
    E, rr = FEES[k]
    return mult * (E + rr * (att - 1.0))


def block_boot_diff(dA, eA, dB, eB, B_=2000, block=120, cap=250, seed=7):
    """paired circular block bootstrap over start dates (same resampled start indices for both rows). returns mean/CI of RMST_A - RMST_B and each."""
    n = len(dA); rng = np.random.default_rng(seed)
    nb = int(np.ceil(n / block)); diffs = np.empty(B_); a = np.empty(B_); b = np.empty(B_)
    for i in range(B_):
        st = rng.integers(0, n, nb)
        ix = ((st[:, None] + np.arange(block)[None, :]) % n).ravel()[:n]
        a[i] = km_rmst(dA[ix], eA[ix], cap); b[i] = km_rmst(dB[ix], eB[ix], cap); diffs[i] = a[i] - b[i]
    q = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    return dict(diff_ci=q(diffs), diff_mean=float(diffs.mean()), a_ci=q(a), b_ci=q(b), prob_a_lower=float((diffs < 0).mean()))
