"""Robustness: reset policy with a time-stop (an account not passed within T sessions is also reset at T) for BUILT vs pick A / D of each plan.
Run: cd backend && PYTHONPATH=. python3 ../docs/results/sprint_mode/timestop.py  (needs summary.json from analyze.py)"""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sprint_lib as SL
S_ = json.load(open(HERE + "/summary.json"))


def chains_T(S, out, ses, n, T):
    P = S.OUT_PASS; ST = (S.OUT_STUCK, S.OUT_BUST)
    d = np.zeros(n); f = np.zeros(n); ev = np.zeros(n, dtype=bool)
    for s in range(n - 1, -1, -1):
        o, k = out[s], int(ses[s])
        if k > T and not (o == S.OUT_OPEN and s + k >= n and k <= T):
            nx = s + T                                   # reset at T
            if nx < n: d[s] = T + d[nx]; f[s] = 1 + f[nx]; ev[s] = ev[nx]
            else: d[s] = T; f[s] = 1; ev[s] = False
        elif o == P: d[s] = k; ev[s] = True
        elif o in ST:
            nx = s + k
            if nx < n: d[s] = k + d[nx]; f[s] = 1 + f[nx]; ev[s] = ev[nx]
            else: d[s] = k; f[s] = 1; ev[s] = False
        else: d[s] = k; ev[s] = False
    return d, f, ev


res = {}
print("| plan | row | T | JUDGE exp days | JUDGE P(<=60d) | JUDGE exp attempts | JUDGE exp cost | ALL exp days |\n|---|---|---|---|---|---|---|---|")
for k in (150, 100, 50, 25):
    for nm_ in ("BUILT", "A"):
        key = S_[str(k)][nm_]["key"]; p = json.loads(key.split("|", 1)[1])
        S, r = SL.roll_plan(k, p)
        out, ses, n = SL.attempts(S, r, None)
        for T in (None, 90, 60):
            d, f, ev = (SL.chains(S, out, ses, n) if T is None else chains_T(S, out, ses, n, T))
            vals = {}
            for w, lo in (("JUDGE", S.J0), ("ALL", 0)):
                dd, ff, ee = d[lo:], f[lo:], ev[lo:].astype(int)
                aT = np.where(ee == 1, ff + 1.0, ff + 0.5)
                att = SL.km_rmst(aT, ee, 40.0)
                vals[w] = (SL.km_rmst(dd, ee, 250), 100 * SL.km_cdf(dd, ee, 60), att, SL.cost(att, k))
            j, a = vals["JUDGE"], vals["ALL"]
            print(f"| {k}K | {nm_} | {T or 'none'} | {j[0]:.0f} | {j[1]:.1f} | {j[2]:.2f} | ${j[3]:.0f} | {a[0]:.0f} |")
