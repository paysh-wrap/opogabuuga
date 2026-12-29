"""Sizing-schedule search (research only; sizing knobs only, entries/exits untouched).  Run from backend/:  PYTHONPATH=. python3 <this> [stages...]
Stages: base s1 s2 s3 s4 s5 s6 combo   (results cached in results.json, key = plan|json(params)); every unique variant evaluated is counted.
Selection (PICK = starts 2021-10..2023-12) uses ONLY the PICK window; JUDGE (starts 2024-01..2026-10) decides.  25K/50K are searched at stop $100
(the only exact stream; calibrated to smaller_plans within 0.5 pt) and are NOT comparable with the stop-$75 built rows (see RESULTS.md)."""
import sys, os, json, itertools, time
import multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import simlib as L

FN = HERE + "/results.json"
MLL = L.MLLS
ANCHOR = {k: dict(v) for k, v in L.BUILT.items()}
ANCHOR[25] = dict(stop=100, N=1, nc=2, cb=((333, 1),))                                                  # stop-100 equivalent of the built row
ANCHOR[50] = dict(stop=100, N=2, nc=4, nb=((667, 1),), cb=((1000, 3),), dlock=0.4)
FRAC = (0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0)
PLANS = (150, 100, 50, 25)


def nm(k, p): return f"{k}|" + json.dumps(p, sort_keys=True, default=list)


def evj(job):
    k, p = job
    r = L.ev(k, p)
    return nm(k, p), r


def ladders(k, n):
    """NOISE/CANDACE ladders for `n` micros: none, 1-step, 2-step; cushion thresholds = FRAC x MLL (rounded $)"""
    out = [()]
    for f in FRAC:
        for m in range(1, n):
            out.append(((round(f * MLL[k]), m),))
    for f1, f2 in itertools.combinations(sorted(FRAC, reverse=True), 2):
        for m1 in range(2, n):
            for m2 in range(1, m1):
                out.append(((round(f1 * MLL[k]), m1), (round(f2 * MLL[k]), m2)))
    return out


def stage_jobs(k, st):
    b = ANCHOR[k]; out = []
    if st == "s1":      # NOISE size + ladder (CANDACE as built)
        for n in sorted({max(1, b["N"] - 1), b["N"], b["N"] + 1, b["N"] + 2}):
            for lad in ladders(k, n): out.append(dict(b, N=n, nb=lad))
    elif st == "s2":    # CANDACE size + ladder + grow
        for c in sorted({max(1, b["nc"] - 1), b["nc"], b["nc"] + 1, b["nc"] + 2}):
            for lad in ladders(k, c): out.append(dict(b, nc=c, cb=lad))
        for per in (MLL[k] / 6, MLL[k] / 3, MLL[k] / 2):
            for mx in (b["nc"] + 1, b["nc"] + 2):
                out.append(dict(b, cgrow=(round(per), mx)))
    elif st == "s3":    # day lock (NOISE only / NOISE + CANDACE)
        for dl in (None, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
            for da in (False, True): out.append(dict(b, dlock=dl, dlall=da))
    elif st == "s4":    # front-load then protect: bigger size until `frac` of target is banked, then cap
        for n in (b["N"] + 1, b["N"] + 2):
            for c in (b["nc"], b["nc"] + 1):
                for fr in (0.25, 0.4, 0.5, 0.6, 0.7, 0.8):
                    for mn in range(1, n):
                        for mc in sorted({1, max(1, c // 2), b["nc"], None} - {c}, key=lambda x: (x is None, x)):
                            if mc is not None and mc > c: continue
                            out.append(dict(b, N=n, nc=c, nfront=(fr, mn, mc) if mc is not None else (fr, mn)))
    elif st == "s5":    # late-day leg (D166 data): sizes x brake cushion
        for ng in range(0, 7):
            for f in (None, 0.25, 0.33, 0.5, 0.75):
                if ng <= 1 and f is not None: continue
                out.append(dict(b, ng=ng, gsteps=() if f is None else ((round(f * MLL[k]), 1),)))
    elif st == "s6":    # distance-to-target taper (cap NOISE when the remaining target fraction < frac)
        for fr in (0.1, 0.15, 0.2, 0.3, 0.4):
            for tn in (1, 2, 3):
                if tn < b["N"]: out.append(dict(b, taper=(fr, tn)))
    return [dict(sorted(v.items())) for v in out]


def pickfeas(k, r, br, tol=0.0):
    return r["PICK"]["pass"] >= br["PICK"]["pass"] - tol


def key_metric(r, w="PICK"): return (r[w]["p60"], -(r[w]["med"] or 999))


def run(jobs, store):
    seen = set(); jobs = [j for j in jobs if nm(*j) not in store and not (nm(*j) in seen or seen.add(nm(*j)))]
    print(len(jobs), "new jobs", flush=True)
    if not jobs: return
    with mp.Pool(4) as pool:
        for key, r in pool.imap_unordered(evj, jobs, chunksize=8): store[key] = r
    json.dump(store, open(FN, "w"), default=float)


def top(store, k, stage_params, br, n=8, tol=2.0):
    rows = []
    for p in stage_params:
        r = store.get(nm(k, p))
        if r and pickfeas(k, r, br, tol): rows.append((key_metric(r), p))
    rows.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in rows[:n]]


if __name__ == "__main__":
    stages = sys.argv[1:] or ["base", "s1", "s2", "s3", "s4", "s5", "s6", "combo"]
    store = json.load(open(FN)) if os.path.exists(FN) else {}
    t0 = time.time()
    for st in stages:
        if st == "base":
            jobs = []
            for k in PLANS:
                jobs.append((k, dict(sorted(ANCHOR[k].items()))))
                jobs.append((k, dict(sorted(L.BUILT[k].items()))))
            late = {150: (4, 2250), 100: (2, 1000), 50: (2, 667)}
            for k, (ng, cu) in late.items():
                jobs.append((k, dict(sorted(dict(ANCHOR[k], ng=ng, gsteps=((cu, 1),)).items()))))
            run(jobs, store)
        elif st == "combo":
            jobs = []
            for k in PLANS:
                b = dict(sorted(ANCHOR[k].items())); br = store[nm(k, b)]
                pools = []
                for s in ("s1", "s2", "s3", "s4", "s5", "s6"):
                    tp = top(store, k, stage_jobs(k, s), br)
                    pools.append(tp)
                    print(k, s, "top", len(tp), flush=True)
                for (a, bb) in itertools.combinations(range(len(pools)), 2):
                    for p1 in pools[a][:5]:
                        for p2 in pools[bb][:5]:
                            diff1 = {x: v for x, v in p1.items() if b.get(x) != v}; diff2 = {x: v for x, v in p2.items() if b.get(x) != v}
                            if set(diff1) & set(diff2): continue
                            jobs.append((k, dict(sorted(dict(b, **diff1, **diff2).items()))))
                # triples of the very best singles
                best = [pl[0] for pl in pools if pl]
                for tri in itertools.combinations(best, 3):
                    ds = [{x: v for x, v in p.items() if b.get(x) != v} for p in tri]
                    if len(set().union(*[set(d) for d in ds])) != sum(len(d) for d in ds): continue
                    jobs.append((k, dict(sorted(dict(b, **ds[0], **ds[1], **ds[2]).items()))))
            run(jobs, store)
        else:
            run([(k, v) for k in PLANS for v in stage_jobs(k, st)], store)
        print(st, "done", round(time.time() - t0), "s; store", len(store), flush=True)
