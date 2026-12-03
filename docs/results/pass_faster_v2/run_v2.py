"""pass_faster_v2 driver (research only). Run: cd backend && PYTHONPATH=. python3 <this> . Uses sim150_local.py/final_local.py (path-patched copies) + prep.py inputs rebuilt from repo streams.
Metrics per config: pass %, P(pass<=45d), P(pass<=60d), median; ALL (2021-10..2026-10 starts) and JUDGE (starts 2024+)."""
import sys, json, itertools, numpy as np, multiprocessing as mp
sys.path.insert(0, "/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
FEE = {25: 116., 50: 120., 100: 190., 150: 255.}
BUILT = dict(F.BUILT)
# 25K/50K built rows use a $75 NOISE stop; that stream is not in the repo -> proxy with the $100 stream (flagged)
PROXY = {25: dict(BUILT[25], stop=100), 50: dict(BUILT[50], stop=100, lock=100)}
BASE = {150: BUILT[150], 100: BUILT[100], 50: PROXY[50], 25: PROXY[25]}
def m(e, w): return {x: (None if e[w][x] is None else round(float(e[w][x]), 1)) for x in ("pass", "p45", "p60", "med", "p75")}
def run(job):
    name, k, p, dll = job
    S = F.sim(k, dll); e = S.evaluate(S.mk(**F.cfg(k, **p))); r = e["_roll"]
    out, ses = r["out"], r["ses"]; L = len(out); P = S.OUT_PASS; ST = (S.OUT_STUCK, S.OUT_BUST); J0 = S.J0
    def chain(s):
        d = n = 0
        while s < L:
            o, kk = out[s], ses[s]
            if o == P: return d + kk, n + 1
            if o in ST: d += kk; s += kk; n += 1; continue
            return None
        return None
    def st(f, rng, lim=(45, 60)):
        v = [f(s) for s in rng]; fin = [x for x in v if x]
        if not fin: return None
        d = np.array([x[0] for x in fin]); n = np.array([x[1] for x in fin])
        return dict(p45=round(100 * float((d <= 45).sum()) / len(v), 1), p60=round(100 * float((d <= 60).sum()) / len(v), 1), med=float(np.median(d)), evals=round(float(n.mean()), 2), cost=round(float(n.mean()) * FEE[k]), cens=round(100 * (1 - len(fin) / len(v)), 1))
    res = dict(name=name, k=k, p=json.loads(json.dumps(p, default=list)), dll=dll, ALL=m(e, "ALL"), JUDGE=m(e, "JUDGE"), profit=round(e["static"]["profit"]))
    for tag, rng in (("ALL", range(0, L - 250)), ("JUDGE", range(J0, L - 100))):
        res["reset_" + tag] = st(chain, rng)
        for M, g in ((2, 10), (3, 10), (3, 20), (5, 10)):   # staggered portfolio: first pass in calendar days from the first start
            def pf(s, M=M, g=g):
                v = [chain(s + g * i) for i in range(M)]
                v = [(g * i + x[0], x[1]) for i, x in enumerate(v) if x]
                if len(v) < M: return None
                return min(a for a, _ in v), sum(b for _, b in v)
            res[f"stag{M}x{g}_{tag}"] = st(pf, rng)
    return res
def variants(k):
    b = BASE[k]; M = F.MLL[k]; out = [("BASE", dict(b))]
    for dl in (0.3, 0.4, 0.5, 0.6, 0.8, 0.9): out.append((f"dlock{dl}", dict(b, dlock=dl)))
    for dl in (0.5, 0.7): out.append((f"dlock{dl}+all", dict(b, dlock=dl, dlall=True)))
    for per in (M / 6, M / 4, M / 3): out.append((f"cgrow/{round(per)}", dict(b, cgrow=(round(per), b["nc"] + 2))))
    for s in (0.75, 1.25):
        out.append((f"bands x{s}", dict(b, nb=tuple((round(d * s), n) for d, n in b.get("nb", ())), cb=tuple((round(d * s), n) for d, n in b.get("cb", ())))))
    out.append(("N+1", dict(b, N=b["N"] + 1))); out.append(("nc+1", dict(b, nc=b["nc"] + 1)))
    for tn in (1, 2): out.append((f"taper.25/{tn}", dict(b, taper=(0.25, tn))))
    for lk in (80, 120): out.append((f"lock{lk}(stream fixed 100: n/a)", None)) if False else None
    out.append(("consoff", dict(b, consoff=True)))
    out.append(("consoff+dlock0.5", dict(b, consoff=True, dlock=0.5)))
    out.append(("consoff+dlock0.3", dict(b, consoff=True, dlock=0.3)))
    out.append(("consoff+N+1", dict(b, consoff=True, N=b["N"] + 1)))
    out.append(("consoff+nc+1", dict(b, consoff=True, nc=b["nc"] + 1)))
    return out
if __name__ == "__main__":
    jobs = [(n, k, dict(sorted(p.items())), True) for k in (25, 50, 100, 150) for n, p in variants(k)]
    jobs += [("DLLOFF BASE", 25, dict(sorted(BASE[25].items())), False), ("DLLOFF consoff", 25, dict(sorted(dict(BASE[25], consoff=True).items())), False)]
    with mp.Pool(4) as pool: R = pool.map(run, jobs, chunksize=1)
    json.dump(R, open("/home/user/opogabuuga/docs/results/pass_faster_v2/results.json", "w"), indent=0, default=float)
    print("done", len(R))
