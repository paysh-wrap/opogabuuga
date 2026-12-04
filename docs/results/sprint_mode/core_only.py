"""Core-only (no D166 late leg) cost-capped pick per plan (PICK exp days min, PICK cost <= 1.5x built), judged on JUDGE. Needs grid.json.
Run: cd backend && PYTHONPATH=. python3 ../docs/results/sprint_mode/core_only.py"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sprint_lib as SL
G = json.load(open(HERE + "/grid.json"))
def cst(k, r, w):
    E, rr = SL.FEES[k]; return E + rr * (r[w]["chain"]["exp_att"] - 1)
print("| plan | core-only pick | PICK exp days (built) | JUDGE exp days (built) | JUDGE pass % (built) | JUDGE cost (built) | cost ratio |\n|---|---|---|---|---|---|---|")
for k in (150, 100, 50, 25):
    rows = [(key, r) for key, r in G.items() if key.startswith(f"{k}|")]
    bk = f"{k}|" + json.dumps(dict(sorted(SL.BUILT[k].items())), sort_keys=True, default=list); B = G[bk]
    ok = [(key, r) for key, r in rows if json.loads(key.split("|", 1)[1]).get("ng", 0) == 0 and cst(k, r, "PICK") <= 1.5 * cst(k, B, "PICK") and key != bk]
    key, r = min(ok, key=lambda x: x[1]["PICK"]["chain"]["exp_days"]); p = json.loads(key.split("|", 1)[1])
    print(f"| {k}K | N{p['N']} C{p['nc']} brake {'yes' if p.get('nb') else 'no'} | {r['PICK']['chain']['exp_days']:.0f} ({B['PICK']['chain']['exp_days']:.0f}) | {r['JUDGE']['chain']['exp_days']:.0f} ({B['JUDGE']['chain']['exp_days']:.0f}) | {r['JUDGE']['single']['pas']:.1f} ({B['JUDGE']['single']['pas']:.1f}) | ${cst(k, r, 'JUDGE'):.0f} (${cst(k, B, 'JUDGE'):.0f}) | {cst(k, r, 'JUDGE') / cst(k, B, 'JUDGE'):.2f} |")
