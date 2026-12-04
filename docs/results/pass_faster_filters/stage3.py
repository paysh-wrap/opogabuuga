"""Stage 3: frozen candidates (chosen on PICK by stage1, see RESULTS.md) -> judge window test with paired block bootstrap (block 120, 5000 resamples), Holm, win-rate gate.
Run from backend/: PYTHONPATH=/home/user/opogabuuga/docs/results/pass_faster_filters:. python3 stage3.py"""
import json, numpy as np, pandas as pd, filterlib as FL
B_, BL, NB = 5000, 120, None
FROZEN = ["vix>30|N", "vix<16|C", "prange/ATR>2.0|N", "against gap(>0.1)|C"]
rng = np.random.default_rng(11)


def starts(S, r, win):
    o, n = r["out"], r["ses"]; L = len(o)
    if win == "JUDGE": lo, hi = S.J0, L - 60
    else:
        o, n, _ = S.window_view(r, "PICK"); lo, hi = 0, S.P1 - 60 + 1
    p = (o == S.OUT_PASS)
    a = np.vstack([p, p & (n <= 45), p & (n <= 60)]).astype(float) * 100
    return a[:, lo:hi]


def boot_idx(N):
    nb = int(np.ceil(N / BL)); st = rng.integers(0, N - BL + 1, size=(B_, nb))
    return (st[:, :, None] + np.arange(BL)[None, None, :]).reshape(B_, -1)[:, :N]


def paired(a0, a1):
    d = a1 - a0; N = d.shape[1]; ix = boot_idx(N); bs = np.stack([d[:, ix[:, :]].mean(axis=2)[m] for m in range(3)] if False else [d[m][ix].mean(axis=1) for m in range(3)])
    return d.mean(axis=1), bs


def wr_paired(T, keep, sel, strat):
    """paired day-block bootstrap of WR(kept)-WR(all) for a strategy ('N','C','ALL') inside window mask sel"""
    m = sel & (T.strat == strat if strat != "ALL" else True)
    t = T[m]; days = sorted(t.d.unique()); idx = {d: i for i, d in enumerate(days)}
    di = t.d.map(idx).values; w = t.win.values.astype(float); k = keep[t.index].values
    nd = len(days)
    cnt = lambda x: np.bincount(di, weights=x, minlength=nd)
    n0, w0, n1, w1 = cnt(np.ones(len(t))), cnt(w), cnt(k.astype(float)), cnt(w * k)
    ptd = 100 * (w1.sum() / n1.sum() - w0.sum() / n0.sum()) if n1.sum() else np.nan
    nb = int(np.ceil(nd / BL)); st = rng.integers(0, nd - BL + 1, size=(B_, nb)); ix = (st[:, :, None] + np.arange(BL)[None, None, :]).reshape(B_, -1)[:, :nd]
    with np.errstate(all="ignore"):
        bs = 100 * (w1[ix].sum(1) / n1[ix].sum(1) - w0[ix].sum(1) / n0[ix].sum(1))
    return dict(wr0=100 * w0.sum() / n0.sum(), wr1=100 * w1.sum() / n1.sum() if n1.sum() else None, d=ptd, lo=float(np.nanpercentile(bs, 2.5)), hi=float(np.nanpercentile(bs, 97.5)),
                n0=int(n0.sum()), n1=int(n1.sum()), e0=float(t.u.mean()), e1=float(t.u[k].mean()) if k.sum() else None)


if __name__ == "__main__":
    S0 = FL.make_sim(150); T = FL.base_streams(S0)
    cf = {f"{c[1]}": c for c in FL.configs()}
    judge = (T.d >= "2024-01-01").values; pick = ~judge
    base = {k: FL.run_plan(k) for k in (150, 100)}
    # reproduction check (exact)
    for k, (S, r) in base.items():
        a = starts(S, r, "JUDGE"); o, n = r["out"], r["ses"]; p = o == S.OUT_PASS
        print("built", k, "ALL pass %.1f p60 %.1f med %.0f" % (100 * p.mean(), 100 * (p & (n <= 60)).mean(), np.median(n[p])))
    res = []
    for nm in FROZEN:
        fam, _, ap, skip = cf[nm]
        sk = skip(T).fillna(False).values & T.strat.isin(list(ap)).values
        keep = pd.Series(~sk, index=T.index)
        kn = set(T[keep & (T.strat == "N")].i); kc = set(T[keep & (T.strat == "C")].i)
        rec = dict(name=nm, skipped_pick=int((sk & pick).sum()), skipped_judge=int((sk & judge).sum()), wr={}, plans={})
        for wn, sel in (("PICK", pd.Series(pick, index=T.index)), ("JUDGE", pd.Series(judge, index=T.index))):
            rec["wr"][wn] = {s: wr_paired(T, keep, sel, s) for s in ("N", "C", "ALL")}
        for k in (150, 100):
            S, r = FL.run_plan(k, kn, kc); S0_, r0 = base[k]
            P = {}
            for wn in ("PICK", "JUDGE"):
                a0, a1 = starts(S0_, r0, wn), starts(S, r, wn); pt, bs = paired(a0, a1)
                P[wn] = dict(base=a0.mean(axis=1).tolist(), filt=a1.mean(axis=1).tolist(), d=pt.tolist(), lo=np.percentile(bs, 2.5, axis=1).tolist(), hi=np.percentile(bs, 97.5, axis=1).tolist(),
                             p_p60=float((1 + (bs[2] <= 0).sum()) / (B_ + 1)))
            o, n = r["out"], r["ses"]; o0, n0 = r0["out"], r0["ses"]
            P["ALL"] = dict(pass_=100 * float((o == S.OUT_PASS).mean()), base_pass=100 * float((o0 == S.OUT_PASS).mean()))
            rec["plans"][k] = P
        # proxy 50K / 25K (directional only, $100-stop NOISE stream, built $75 stream not rebuildable)
        for k in (50, 25):
            Sb, rb = FL.run_plan(k, proxy=True); S, r = FL.run_plan(k, kn, kc, proxy=True)
            a0, a1 = starts(Sb, rb, "JUDGE"), starts(S, r, "JUDGE"); pt, bs = paired(a0, a1)
            q0, q1 = starts(Sb, rb, "PICK"), starts(S, r, "PICK"); pp, _ = paired(q0, q1)
            rec["plans"][k] = dict(proxy=True, JUDGE=dict(base=a0.mean(axis=1).tolist(), d=pt.tolist(), lo=np.percentile(bs, 2.5, axis=1).tolist(), hi=np.percentile(bs, 97.5, axis=1).tolist()), PICK=dict(d=pp.tolist()))
        res.append(rec)
    # Holm across (candidate x {150,100}) on one-sided P(<=60) p-values (judge)
    tests = [(i, k, rec["plans"][k]["JUDGE"]["p_p60"]) for i, rec in enumerate(res) for k in (150, 100)]
    order = sorted(tests, key=lambda t: t[2]); m = len(order); run = 0.0
    for j, (i, k, p) in enumerate(order):
        run = max(run, min(1.0, (m - j) * p)); res[i]["plans"][k]["JUDGE"]["holm_p"] = run
    json.dump(res, open(FL.HERE + "/stage3_results.json", "w"), default=float, indent=1)
    print("done")
