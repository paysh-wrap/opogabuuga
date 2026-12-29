"""Reads results.json -> tables (stdout). Selection on PICK window only; JUDGE decides.  python3 report.py"""
import json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import simlib as L, search as S
st = json.load(open(HERE + "/results.json"))
def get(k, p): return st[S.nm(k, dict(sorted(p.items())))]
def line(r):
    f = lambda w: "%.1f / %.1f / %.1f / %s / %s" % (r[w]["pass"], r[w]["p45"], r[w]["p60"], "%.0f" % r[w]["med"] if r[w]["med"] else "-", "%.0f" % r[w]["p75"] if r[w]["p75"] else "-")
    return f("ALL"), f("PICK"), f("JUDGE")
def diff(k, p):
    b = S.ANCHOR[k]; d = {x: v for x, v in p.items() if b.get(x) != v and not (x not in b and v in (None, False, (), 0))}
    return json.dumps(d, default=list)
out = {}
for k in S.PLANS:
    pref = f"{k}|"; allr = [(json.loads(key.split("|", 1)[1]), r) for key, r in st.items() if key.startswith(pref)]
    br = get(k, S.ANCHOR[k]); n = len(allr)
    print(f"\n=== {k}K  variants evaluated: {n}")
    print("anchor", diff(k, S.ANCHOR[k]) or "{}", "ALL", line(br)[0], "| PICK", line(br)[1], "| JUDGE", line(br)[2])
    for name, tol in (("STRICT (PICK pass >= anchor)", 0.0), ("RELAXED (PICK pass >= anchor-3)", 3.0)):
        c = [(p, r) for p, r in allr if r["PICK"]["pass"] >= br["PICK"]["pass"] - tol and r["PICK"]["p60"] > br["PICK"]["p60"]]
        c.sort(key=lambda x: (x[1]["PICK"]["p60"], -(x[1]["PICK"]["med"] or 999)), reverse=True)
        print(name, "PICK-feasible & faster:", len(c))
        for p, r in c[:4]:
            a, pk, j = line(r)
            win = r["JUDGE"]["pass"] >= br["JUDGE"]["pass"] and r["JUDGE"]["p60"] > br["JUDGE"]["p60"] and (r["JUDGE"]["med"] or 999) < (br["JUDGE"]["med"] or 999) and r["ALL"]["pass"] >= max(70 if k >= 100 else 0, br["ALL"]["pass"])
            print("  ", "WIN" if win else "no ", diff(k, p)); print("      ALL", a, "| PICK", pk, "| JUDGE", j, "| profit %.0f dsh %s" % (r["profit"], r["dsh_pass_share"]))
