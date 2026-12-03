"""pass_faster_v2: levers 1-4 on the built fast-pass rows. Run from backend/: PYTHONPATH=. python3 levers.py
Reuses pass_fastest/final_search/final.py (same sim). Per-start arrays (out, ses) of the 5y rolling run drive:
 - staggered N-account portfolios (same signals, starts offset by s days) -> first pass
 - reset policies (immediate / wait w / time-stop T) -> days & $ to first pass
 - new brake/lock values tested vs built (feas rule from final.py)."""
import sys, json, numpy as np
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_fastest/final_search")
import final as F
FEE = {25: 116., 50: 120., 100: 190., 150: 255.}   # eval = reset (25K verified, others UNVERIFIED)
TARGET = {25: 1250., 50: 3000., 100: 6000., 150: 9000.}
res = {}
for k in (25, 50, 100, 150):
    S = F.sim(k, True); c = F.cfg(k, **F.BUILT[k]); e = S.evaluate(S.mk(**c)); r = e["_roll"]
    out, ses = r["out"], r["ses"]; L = len(out); P = S.OUT_PASS; ST = (S.OUT_STUCK, S.OUT_BUST)
    jt = S.J0
    def chain(s, wait=0, T=None):
        d = 0; n = 0
        while s < L:
            o, kk = out[s], ses[s]
            if T and kk > T: d += T + wait; s += T + wait; n += 1; continue
            if o == P: return d + kk, n + 1
            if o in ST: d += kk + wait; s += kk + wait; n += 1; continue
            return None
        return None
    def stat(f, rng):
        v = [f(s) for s in rng]; v = [x for x in v if x]
        d = np.array([x[0] for x in v]); n = np.array([x[1] for x in v])
        return dict(med=float(np.median(d)), p75=float(np.percentile(d, 75)), cost=float(np.mean(n) * FEE[k]), att=float(np.mean(n)), n=len(v))
    R = {"pass": e["ALL"]["pass"], "med": e["ALL"]["med"], "p75": e["ALL"]["p75"], "judge_pass": e["JUDGE"]["pass"], "judge_med": e["JUDGE"]["med"]}
    rngA, rngJ = range(0, L - 300), range(jt, L - 150)
    R["reset_now"] = stat(lambda s: chain(s), rngA); R["reset_now_J"] = stat(lambda s: chain(s), rngJ)
    for w in (5, 10, 20): R[f"reset_wait{w}"] = stat(lambda s: chain(s, w), rngA)
    for T in (30, 45, 60, 90): R[f"reset_T{T}"] = stat(lambda s: chain(s, 0, T), rngA); R[f"reset_T{T}_J"] = stat(lambda s: chain(s, 0, T), rngJ)
    # staggered portfolios: M accounts start at s, s+g, s+2g ... each with reset-now chain; first pass (calendar) = min(g*i + days_i)
    for M, g in ((2, 1), (2, 5), (3, 5), (5, 5), (5, 10), (5, 20)):
        def pf(s, M=M, g=g):
            v = [chain(s + g * i) for i in range(M)]
            if any(x is None for x in v): return None
            return (min(g * i + x[0] for i, x in enumerate(v)), sum(x[1] for x in v))
        R[f"stagger_{M}x{g}"] = stat(pf, rngA); R[f"stagger_{M}x{g}_J"] = stat(pf, rngJ)
    res[k] = R
    print(k, json.dumps(R, default=float)[:300], flush=True)
json.dump(res, open("levers.json", "w"), indent=1, default=float)
