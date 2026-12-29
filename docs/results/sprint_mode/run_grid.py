"""SPRINT grid. Run: cd backend && PYTHONPATH=. python3 ../docs/results/sprint_mode/run_grid.py
Per plan: NOISE micros N x CANDACE micros nc x brake {none, built, prop} x late leg {0, D166 option, 2x}. Everything else (day lock, lock, Lucid rules) as built.
Writes grid.json: per config, per window (ALL/PICK/JUDGE): single-attempt stats + reset-chain stats (KM, immediate restart)."""
import sys, os, json, itertools, math, time
import multiprocessing as mp
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sprint_lib as SL

NS = {25: [1, 2, 3, 4, 5], 50: [2, 3, 4, 6, 8, 10], 100: [3, 4, 6, 8, 10, 12, 15], 150: [5, 6, 8, 10, 12, 15, 18, 22]}
CS = {25: [2, 3, 4, 5, 6, 8, 10], 50: [4, 6, 8, 10, 12, 16, 20], 100: [3, 5, 8, 12, 16, 20, 25], 150: [5, 7, 10, 14, 18, 24, 30, 40]}
BR = ("none", "built", "prop")
LT = (0, 1, 2)          # late leg multiples of the D166 option size


def make(k, N, nc, br, lt):
    b = dict(SL.BUILT[k]); M = SL.MLL[k]
    bn, bc = SL.BUILT[k]["N"], SL.BUILT[k]["nc"]
    if br == "none":
        b.update(nb=(), cb=(), grow=None)
    elif br == "built":
        if N != bn: b["grow"] = None            # built NOISE growth ladder only belongs to the built size
    else:  # proportional ladder: half size below 50% of MLL cushion, 1 micro below 33%
        b.update(nb=((round(.5 * M), max(1, N // 2)), (round(.33 * M), 1)), cb=((round(.5 * M), max(1, nc // 2)), (round(.33 * M), 1)), grow=None)
    b.update(N=N, nc=nc)
    if lt:
        ng, cu = SL.LATE_OPT[k]
        b.update(ng=ng * lt, gsteps=() if br == "none" else ((cu, 1),))
    return dict(sorted(b.items()))


def nm(k, p): return f"{k}|" + json.dumps(p, sort_keys=True, default=list)


def evaluate(job):
    k, p = job
    S, r = SL.roll_plan(k, p)
    res = {}
    for w in ("ALL", "PICK", "JUDGE"):
        cs, _ = SL.chain_stats(S, r, w)
        res[w] = dict(single=SL.single_stats(S, r, w), chain=cs)
    return nm(k, p), res


def grid(k):
    out = []
    for N, nc, br, lt in itertools.product(NS[k], CS[k], BR, LT):
        if br == "none" and False: continue
        out.append((k, make(k, N, nc, br, lt)))
    bt = (k, dict(sorted(SL.BUILT[k].items())))
    return [bt] + out


if __name__ == "__main__":
    jobs = []
    for k in (25, 50, 100, 150): jobs += grid(k)
    seen = set(); jobs = [j for j in jobs if not (nm(*j) in seen or seen.add(nm(*j)))]
    print(len(jobs), "configs", flush=True); t0 = time.time()
    store = {}
    with mp.Pool(4) as pool:
        for i, (key, r) in enumerate(pool.imap_unordered(evaluate, jobs, chunksize=4)):
            store[key] = r
            if i % 200 == 0: print(i, round(time.time() - t0), "s", flush=True)
    json.dump(store, open(HERE + "/grid.json", "w"), default=float)
    print("done", len(store), round(time.time() - t0), "s")
