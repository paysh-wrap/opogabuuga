"""Filter library for pass_faster_filters (research only). Features known BEFORE entry (prior-day closes; QQQ RTH open known at 09:30, all entries >= 09:35).
Run scripts from backend/: PYTHONPATH=. python3 <script>."""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
HERE = os.path.dirname(os.path.abspath(__file__)); DD = HERE + "/data/"
PV, COST1 = 2.0, 2.0
FOMC = """2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09""".split()   # from memory of the public Fed calendar: UNVERIFIED


def daily():
    rd = lambda n: pd.read_csv(DD + n + ".csv", index_col=0, parse_dates=True)
    q, vix, vxn = rd("QQQ"), rd("VIX"), rd("VXN")
    f = pd.DataFrame(index=q.index)
    tr = pd.concat([q.High - q.Low, (q.High - q.Close.shift()).abs(), (q.Low - q.Close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().shift(1)                       # ATR known at prior close
    f["gap_atr"] = (q.Open - q.Close.shift()) / atr            # RTH open vs prior RTH close: known at 09:30
    f["rng_atr"] = ((q.High - q.Low) / atr).shift(1)           # prior day range / ATR (ATR as of that day's prior close)
    f["t20"] = np.sign(q.Close.shift() - q.Close.rolling(20).mean().shift()) # prior close vs SMA20
    f["t50"] = np.sign(q.Close.shift() - q.Close.rolling(50).mean().shift())
    f["ret5"] = np.sign(q.Close.shift() / q.Close.shift(6) - 1)
    f["pret"] = (q.Close.shift() / q.Close.shift(2) - 1) * 100
    f["vix"] = vix.Close.reindex(q.index).shift(); f["vxn"] = vxn.Close.reindex(q.index).shift()
    f["vix_chg"] = (vix.Close.reindex(q.index).pct_change() * 100).shift(); f["vxn_chg"] = (vxn.Close.reindex(q.index).pct_change() * 100).shift()
    f["dow"] = f.index.dayofweek
    f.index = f.index.strftime("%Y-%m-%d"); return f


def base_streams(S):
    """the exact trade rows the sim uses (original loaders): returns DataFrame with strat, d, ek, xk, side, u (per-micro $ pnl), win, key"""
    n = S.noise_df(100, 100, 3, False)
    c = S.candace_df(1000)
    N = pd.DataFrame(dict(strat="N", d=n.d.values, ek=n.ek.values.astype(float), xk=n.xk.values + 0.5, side=n.side.values.astype(int), u=n.pnl.values.astype(float), i=np.arange(len(n))))
    C = pd.DataFrame(dict(strat="C", d=c.day.values, ek=c.idx.values.astype(float), xk=c.exit_idx.values.astype(float), side=np.where(c.dir.values == "LONG", 1, -1),
                          u=c.p1.values * PV - COST1, i=np.arange(len(c))))
    T = pd.concat([N, C], ignore_index=True); T["win"] = T.u > 0
    f = daily(); T = T.join(f, on="d")
    # cross-strategy same-day closed outcomes (exit before this entry)
    def other(row_s):
        res = {}
        for d, g in T.groupby("d"):
            for ix, r in g.iterrows():
                o = g[(g.strat != r.strat) & (g.xk < r.ek)]
                res[ix] = (len(o), int((o.u < 0).sum()), int((o.u > 0).sum()))
        return res
    oth = other(None)
    T["o_n"] = [oth[i][0] for i in T.index]; T["o_loss"] = [oth[i][1] for i in T.index]; T["o_win"] = [oth[i][2] for i in T.index]
    sm = [g for _, g in T.groupby("d")]
    T = T.sort_values(["d", "ek"]).reset_index(drop=True)
    # same-day any earlier closed loss (any strategy) 
    T["s_loss"] = 0
    for d, g in T.groupby("d"):
        for ix, r in g.iterrows():
            T.loc[ix, "s_loss"] = int(((g.xk < r.ek) & (g.u < 0)).sum())
    # prior trading-day P&L (unit $/micro sum): own strategy and combined
    dayall = T.groupby("d").u.sum(); dayN = T[T.strat == "N"].groupby("d").u.sum(); dayC = T[T.strat == "C"].groupby("d").u.sum()
    ds = sorted(T.d.unique())
    def prior(series, d):
        k = np.searchsorted(ds, d)
        for j in range(k - 1, -1, -1):
            if ds[j] in series.index: return series[ds[j]]
        return np.nan
    T["p_all"] = [prior(dayall, d) for d in T.d]
    T["p_own"] = [prior(dayN if s == "N" else dayC, d) for d, s in zip(T.d, T.strat)]
    T["fomc"] = T.d.isin(FOMC)
    T["tm"] = T.ek
    return T


def configs():
    """name -> (family, strategies, skip(T)->bool Series). skip=True drops the trade. Every config here is tried and logged."""
    out = []
    def add(fam, nm, skip):
        for ap, lab in (("N", "N"), ("C", "C"), ("NC", "both")):
            out.append((fam, f"{nm}|{lab}", ap, skip))
    for t in (18, 20, 22, 25, 30): add("vix_hi", f"vix>{t}", lambda T, t=t: T.vix > t)
    for t in (14, 15, 16, 18): add("vix_lo", f"vix<{t}", lambda T, t=t: T.vix < t)
    for t in (5, 10, 15): add("vix_up", f"vixchg>{t}%", lambda T, t=t: T.vix_chg > t)
    for t in (-5, -10): add("vix_dn", f"vixchg<{t}%", lambda T, t=t: T.vix_chg < t)
    for t in (22, 25, 28, 32): add("vxn_hi", f"vxn>{t}", lambda T, t=t: T.vxn > t)
    for t in (18, 20): add("vxn_lo", f"vxn<{t}", lambda T, t=t: T.vxn < t)
    for t in (1.2, 1.5, 2.0): add("rng_hi", f"prange/ATR>{t}", lambda T, t=t: T.rng_atr > t)
    for t in (0.6, 0.8): add("rng_lo", f"prange/ATR<{t}", lambda T, t=t: T.rng_atr < t)
    for t in (0.5, 0.75, 1.0): add("gap_big", f"|gap|/ATR>{t}", lambda T, t=t: T.gap_atr.abs() > t)
    for t in (0.1, 0.25): add("gap_small", f"|gap|/ATR<{t}", lambda T, t=t: T.gap_atr.abs() < t)
    for t in (0.1, 0.25, 0.5):
        add("gap_against", f"against gap(>{t})", lambda T, t=t: (T.gap_atr.abs() > t) & (np.sign(T.gap_atr) != T.side))
        add("gap_with", f"with gap(>{t})", lambda T, t=t: (T.gap_atr.abs() > t) & (np.sign(T.gap_atr) == T.side))
    for c_ in ("t20", "t50", "ret5"):
        add("trend_ctr", f"counter-{c_}", lambda T, c_=c_: T[c_] * T.side < 0)
        add("trend_with", f"with-{c_}", lambda T, c_=c_: T[c_] * T.side > 0)
    add("trend_long_dn", "long when t20<0", lambda T: (T.side > 0) & (T.t20 < 0))
    add("trend_short_up", "short when t20>0", lambda T: (T.side < 0) & (T.t20 > 0))
    for d, n in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri")): add("dow", f"skip {n}", lambda T, d=d: T.dow == d)
    for t in (30, 45, 60, 90): add("t_early", f"entry<min{t}", lambda T, t=t: T.tm < t)
    for t in (120, 180, 240, 300): add("t_late", f"entry>min{t}", lambda T, t=t: T.tm > t)
    # cross-strategy (applies to the strategy named, using the OTHER strategy's earlier closed trade)
    for nm, f_ in (("other lost earlier", lambda T: T.o_loss > 0), ("other won earlier", lambda T: T.o_win > 0), ("other traded earlier", lambda T: T.o_n > 0),
                   ("any earlier loss today", lambda T: T.s_loss > 0)):
        for ap, lab in (("N", "N"), ("C", "C"), ("NC", "both")): out.append(("cross", f"{nm}|{lab}", ap, f_))
    for nm, f_ in (("prior day own<0", lambda T: T.p_own < 0), ("prior day own>0", lambda T: T.p_own > 0),
                   ("prior day all<0", lambda T: T.p_all < 0), ("prior day all>0", lambda T: T.p_all > 0)):
        for ap, lab in (("N", "N"), ("C", "C"), ("NC", "both")): out.append(("prior_pnl", f"{nm}|{lab}", ap, f_))
    add("fomc", "FOMC day", lambda T: T.fomc)
    return out


def apply_filter(S, T, cfgname_ap_skip):
    """patch sim loaders so only kept trades are used. returns nothing; restore with restore()"""
    fam, nm, ap, skip = cfgname_ap_skip
    sk = skip(T).fillna(False).values & T.strat.isin(list(ap)).values
    keep = T[~sk]
    kn = set(keep[keep.strat == "N"].i); kc = set(keep[keep.strat == "C"].i)
    return kn, kc


def make_sim(k, kn=None, kc=None):
    """fresh patched sim for plan k with optional trade keep-sets (indices into the sim's original stream rows)"""
    import lib as L
    S = F.sim(k, True)
    if not hasattr(S, "_orig_noise"):
        S._orig_noise, S._orig_cand = S.noise_df, S.candace_df
    on, oc = S._orig_noise, S._orig_cand
    def mkf(orig, keep):
        if keep is None: return orig
        idx = sorted(keep)
        return lambda *a, **kw: orig(*a, **kw).iloc[idx]
    S.noise_df = mkf(on, kn); S.candace_df = mkf(oc, kc)
    return S


def run_plan(k, kn=None, kc=None, proxy=False):
    S = make_sim(k, kn, kc)
    p = dict(F.BUILT[k]) if not proxy else dict(F.BUILT[k], stop=100, lock=100)
    c = S.mk(**F.cfg(k, **p)); days = S.build_days(c); r = S.roll(c, days)
    return S, r
