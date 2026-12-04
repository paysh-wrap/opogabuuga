"""Size-tilt library (research only). Adds a per-day NOISE size multiplier to the pass_faster_v2 sim by patching its source text in memory (tilt=None = built behaviour).
Multiplier m: q0 = max(1, round(N*m)) replaces N before grow/brake; the plan cap (CAP_TRADE//risk), D57 shrink, room check, DLL, kill distance, day stop are unchanged.
Features use prior closes only. Run from backend/: PYTHONPATH=<this dir>:. python3 <script>."""
import sys, os, io, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
_real_open = open


def _open(path, *a, **k):
    f = _real_open(path, *a, **k)
    if str(path).endswith("sim150_local.py"):
        s = f.read(); f.close()
        reps = [("DEF = dict(stop=250,", "DEF = dict(tilt=None, stop=250,"),
                ("                q = N\n                if gper:\n                    ex = int(cush // gper) - 1\n                    if ex > 0: q = min(gmax, N + ex)\n",
                 "                q = N if not c['tilt'] else max(1, int(round(N * c['tilt'][di])))\n                if gper:\n                    ex = int(cush // gper) - 1\n                    if ex > 0: q = min(max(gmax, q), q + ex)\n")]
        for a_, b_ in reps:
            assert s.count(a_) == 1, a_
            s = s.replace(a_, b_)
        return io.StringIO(s)
    return f


F.open = _open            # F.load_sim reads sim150_local.py through this
import filterlib as FL
HERE = FL.HERE; DD = HERE + "/data/"


def feats():
    rd = lambda n: pd.read_csv(DD + n + ".csv", index_col=0, parse_dates=True)
    q = rd("QQQ"); vix = rd("VIX").Close.reindex(q.index); v3 = rd("VIX3M").Close.reindex(q.index)
    f = pd.DataFrame(index=q.index)
    ch = q.Close.diff(); up = ch.clip(lower=0).ewm(alpha=1 / 5, adjust=False).mean(); dn = (-ch.clip(upper=0)).ewm(alpha=1 / 5, adjust=False).mean()
    f["rsi5"] = (100 - 100 / (1 + up / dn)).shift()
    rg = q.High - q.Low
    f["nr4"] = (rg <= rg.rolling(4).min()).shift(); f["nr7"] = (rg <= rg.rolling(7).min()).shift()
    pos_o = (q.Open - q.Low) / rg; pos_c = (q.Close - q.Low) / rg; big = rg > rg.rolling(14).mean()
    f["trendday"] = (big & (((pos_o < .15) & (pos_c > .85)) | ((pos_o > .85) & (pos_c < .15)))).shift()
    s14 = q.Close.pct_change().rolling(14).std(); ref = s14.expanding(60).median()
    f["vr"] = (ref / s14).shift()                               # >1 = calm vs its own history (expanding median, causal)
    f["ratio3m"] = (vix / v3).shift()
    f["opex"] = ((q.index.dayofweek == 4) & (q.index.day >= 15) & (q.index.day <= 21))
    f.index = f.index.strftime("%Y-%m-%d"); return f


def tilts():
    """list of (family, name, fn(features df)->multiplier Series). Every config here is tried and logged."""
    o = []
    def add(fam, nm, fn): o.append((fam, nm, fn))
    for lo, hi, u, d in ((30, 70, 1.5, .5), (30, 70, 1.5, 1), (30, 70, 1, .5), (35, 65, 1.5, .5), (25, 75, 1.5, .5), (30, 70, 2, .5), (30, 70, 1.25, .75), (30, 70, .5, 1.5)):
        add("rsi5", f"RSI5<{lo} x{u}, >{hi} x{d}", lambda f, lo=lo, hi=hi, u=u, d=d: np.where(f.rsi5 < lo, u, np.where(f.rsi5 > hi, d, 1.0)))
    for n in ("nr4", "nr7"):
        for u in (1.25, 1.5, 2.0, .5): add(n, f"{n.upper()} x{u}", lambda f, n=n, u=u: np.where(f[n] == True, u, 1.0))
    for m in (.75, .5): add("trendday", f"prior trend-day x{m}", lambda f, m=m: np.where(f.trendday == True, m, 1.0))
    add("invvol", "inv-vol clip(.5,2)", lambda f: np.clip(f.vr.fillna(1), .5, 2))
    add("invvol", "inv-vol clip(.75,1.5)", lambda f: np.clip(f.vr.fillna(1), .75, 1.5))
    add("invvol", "inv-vol shrink-only (<=1)", lambda f: np.clip(f.vr.fillna(1), .5, 1))
    add("invvol", "inv-vol grow-only (>=1)", lambda f: np.clip(f.vr.fillna(1), 1, 2))
    add("dirvol", "direct-vol clip(.5,2)", lambda f: np.clip(1 / f.vr.fillna(1), .5, 2))
    add("dirvol", "direct-vol shrink-only", lambda f: np.clip(1 / f.vr.fillna(1), .5, 1))
    add("dirvol", "direct-vol grow-only", lambda f: np.clip(1 / f.vr.fillna(1), 1, 2))
    for m in (.75, .5): add("vix3m", f"VIX/VIX3M>1 x{m}", lambda f, m=m: np.where(f.ratio3m > 1, m, 1.0))
    add("vix3m", "VIX/VIX3M<0.9 x1.5", lambda f: np.where(f.ratio3m < .9, 1.5, 1.0))
    add("vix3m", "VIX/VIX3M>1 x0.5, <0.9 x1.5", lambda f: np.where(f.ratio3m > 1, .5, np.where(f.ratio3m < .9, 1.5, 1.0)))
    for m in (.5, .75, 1.5): add("opex", f"3rd-Friday opex x{m}", lambda f, m=m: np.where(f.opex == True, m, 1.0))
    return o


def mult_array(S, f, fn):
    m = pd.Series(np.asarray(fn(f), dtype=float), index=f.index).reindex(S.DATES).fillna(1.0)
    return [float(x) for x in m.values]


def run(k, mult=None, kn=None, kc=None, proxy=False):
    S = FL.make_sim(k, kn, kc)
    p = dict(F.BUILT[k]) if not proxy else dict(F.BUILT[k], stop=100, lock=100)
    c = S.mk(**F.cfg(k, **p), tilt=mult); r = S.roll(c, S.build_days(c))
    return S, r
