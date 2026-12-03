"""Second-pass analysis (writes tables.md): PICK-selected vs JUDGE-confirmed, exhaustive JUDGE-aware upper bound (overfit, NOT a pick), win rates, anchors."""
import json, sys, os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import search as S, simlib as L
st = json.load(open(HERE + "/results.json")); R = L.R
def diff(k, p):
    b = S.ANCHOR[k]; return json.dumps({x: v for x, v in p.items() if b.get(x) != v and not (x not in b and v in (None, False, (), 0, []))}, default=list)
o = []
n = pd.read_csv(HERE + "/streams/noise_s100_l100_m3_x.csv"); c = pd.read_csv(R + "/pass_faster_c125/streams_candace_base.csv")
o.append(f"Per-trade win rate (unchanged by sizing): NOISE $100 stop {100*(n.pnl>0).mean():.1f}% ({len(n)} trades); CANDACE {100*(c.p1>0).mean():.1f}% ({len(c)} trades); late leg {100*(pd.read_csv(HERE+'/streams/late_app.csv').pts>0).mean():.1f}%.\n")
f = lambda r, w: "%.1f / %.1f / %.1f / %s / %s" % (r[w]["pass"], r[w]["p45"], r[w]["p60"], "%.0f" % r[w]["med"] if r[w]["med"] else "-", "%.0f" % r[w]["p75"] if r[w]["p75"] else "-")
o.append("## Anchors (pass % / P(<=45d) / P(<=60d) / median d / p75 d)\n| plan | row | ALL | PICK 2021-23 | JUDGE 2024-26 | day-stop-hit share of passers |\n|---|---|---|---|---|---|")
late = {150: (4, 2250), 100: (2, 1000), 50: (2, 667)}
for k in S.PLANS:
    r = st[S.nm(k, dict(sorted(S.ANCHOR[k].items())))]; o.append(f"| {k}K | built{' (stop-100 equiv.)' if k<100 else ''} | {f(r,'ALL')} | {f(r,'PICK')} | {f(r,'JUDGE')} | {r['dsh_pass_share']:.0f}% |")
    if k in late:
        r = st[S.nm(k, dict(sorted(dict(S.ANCHOR[k], ng=late[k][0], gsteps=((late[k][1], 1),)).items())))]; o.append(f"| {k}K | built + D166 late leg {late[k][0]}x | {f(r,'ALL')} | {f(r,'PICK')} | {f(r,'JUDGE')} | {r['dsh_pass_share']:.0f}% |")
for k in S.PLANS:
    b = st[S.nm(k, dict(sorted(S.ANCHOR[k].items())))]
    rows = [(json.loads(key.split("|", 1)[1]), r) for key, r in st.items() if key.startswith(f"{k}|")]
    o.append(f"\n## {k}K  ({len(rows)} unique variants)")
    for tag, flt in (("core only (no late leg)", lambda p: not p.get("ng")), ("incl. late leg", lambda p: True)):
        for tol in (0.0, 3.0):
            cand = [(p, r) for p, r in rows if flt(p) and r["PICK"]["pass"] >= b["PICK"]["pass"] - tol and r["PICK"]["p60"] > b["PICK"]["p60"]]
            conf = lambda r: r["JUDGE"]["pass"] >= b["JUDGE"]["pass"] - tol and r["JUDGE"]["p60"] > b["JUDGE"]["p60"] and (r["JUDGE"]["med"] or 999) < (b["JUDGE"]["med"] or 999) and r["ALL"]["pass"] >= max(70.0 if k >= 100 else 0, b["ALL"]["pass"] - tol)
            cand.sort(key=lambda x: x[1]["PICK"]["p60"], reverse=True)
            o.append(f"- {tag}, tolerance {tol:g} pt: PICK-feasible & faster {len(cand)}; JUDGE-confirmed {sum(conf(r) for p,r in cand)}; top-20-by-PICK confirmed {sum(conf(r) for p,r in cand[:20])}")
            if cand:
                p, r = cand[0]; o.append(f"    - top by PICK: `{diff(k,p)}` -> PICK {f(r,'PICK')}; JUDGE {f(r,'JUDGE')}; ALL {f(r,'ALL')}")
    ex = [(p, r) for p, r in rows if not p.get("ng") and r["JUDGE"]["pass"] >= b["JUDGE"]["pass"] and r["ALL"]["pass"] >= b["ALL"]["pass"] and r["JUDGE"]["p60"] > b["JUDGE"]["p60"]]
    ex.sort(key=lambda x: x[1]["JUDGE"]["p60"], reverse=True)
    o.append(f"- exhaustive JUDGE-aware (overfit upper bound, core only, pass >= anchor in JUDGE and ALL): {len(ex)} variants")
    for p, r in ex[:2]: o.append(f"    - `{diff(k,p)}` -> ALL {f(r,'ALL')}; PICK {f(r,'PICK')}; JUDGE {f(r,'JUDGE')}")
open(HERE + "/tables.md", "w").write("\n".join(o) + "\n"); print("\n".join(o))
