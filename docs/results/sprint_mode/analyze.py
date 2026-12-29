"""Picks on PICK (starts 2021-10..2023-12, data cut 2023-12-31), judged on JUDGE (starts 2024-01..2026-10), paired block bootstrap (block 120, 2000 resamples).
Run: cd backend && PYTHONPATH=. python3 ../docs/results/sprint_mode/analyze.py > ../docs/results/sprint_mode/analysis_out.md   (needs grid.json from run_grid.py)"""
import sys, os, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sprint_lib as SL

G = json.load(open(HERE + "/grid.json"))
DOC = {150: (76.4, 82), 100: (71.4, 87), 50: (66.3, 61), 25: (61.8, 56.5)}
NAMES = {25: "25K", 50: "50K", 100: "100K", 150: "150K"}


def P(key): return json.loads(key.split("|", 1)[1])
def cst(k, r, w, mult=1.0, rebuy=False):
    a = r[w]["chain"]["exp_att"]; E, rr = SL.FEES[k]
    return mult * (E + (E if rebuy else rr) * (a - 1))
def lab(p, k):
    b = SL.BUILT[k]
    if not p.get("nb") and not p.get("cb"): br = "none"
    elif p.get("nb") == [list(x) for x in b.get("nb", ())] and p.get("cb") == [list(x) for x in b.get("cb", ())]: br = "built"
    else: br = "prop"
    return f"N{p['N']} C{p['nc']} late{p.get('ng', 0)} brake:{br}"


def row(k, key, r, w):
    s, c = r[w]["single"], r[w]["chain"]
    f = lambda x, d=1: "-" if x is None else f"{x:.{d}f}"
    return (f"| {f(s['pas'])} | {f(s['p10'])}/{f(s['p20'])}/{f(s['p45'])}/{f(s['p60'])} | {f(s['med'],0)} | {f(c['exp_days'],0)} | {f(c['med_days'],0)} | "
            f"{f(c['p20'])}/{f(c['p45'])}/{f(c['p60'])} | {f(c['exp_att'],2)} | ${cst(k, r, w):.0f} |")


def arrays(k, key, win="JUDGE"):
    S, r = SL.roll_plan(k, P(key))
    _, (d, e, aT) = SL.chain_stats(S, r, win)
    return d, e


out = []; summary = {}
out.append("## Calibration of the built rows (single attempt, ALL starts 2021-10..2026-10)\n")
out.append("| plan | sim pass % | sim median d | documented pass % / med d | gap pass (pts) | gap med (d) | note |\n|---|---|---|---|---|---|---|")
for k in (150, 100, 50, 25):
    bk = [key for key in G if key.startswith(f"{k}|") and P(key) == dict(sorted(SL.BUILT[k].items()), **{}) or False]
    key = SL.nm if False else None
    bkey = f"{k}|" + json.dumps(dict(sorted(SL.BUILT[k].items())), sort_keys=True, default=list)
    r = G[bkey]; s = r["ALL"]["single"]; d = DOC[k]
    note = "exact stream" if k in (150, 100) else "PROXY: $100-stop stream (built rows use a $75 stop, not rebuildable) - directional only"
    out.append(f"| {NAMES[k]} | {s['pas']:.1f} | {s['med']:.0f} | {d[0]} / {d[1]} | {s['pas'] - d[0]:+.1f} | {s['med'] - d[1]:+.0f} | {note} |")
out.append("")

HDR = "| pass % | P(pass<=10/20/45/60d) | median d | reset: exp days (cap 250) | reset: median d | reset: P(<=20/45/60d) | exp attempts | exp cost |\n|---|---|---|---|---|---|---|---|"
all_tables = {}
for k in (150, 100, 50, 25):
    rows = [(key, r) for key, r in G.items() if key.startswith(f"{k}|")]
    bkey = f"{k}|" + json.dumps(dict(sorted(SL.BUILT[k].items())), sort_keys=True, default=list)
    B = G[bkey]
    picks = {}
    bc = cst(k, B, "PICK")
    ok = [(key, r) for key, r in rows if cst(k, r, "PICK") <= 1.5 * bc and key != bkey]
    picks["A cost-capped fastest (PICK exp days min, PICK cost <= 1.5x built)"] = min(ok, key=lambda x: x[1]["PICK"]["chain"]["exp_days"])[0]
    picks["B unconstrained fastest (PICK exp days min)"] = min([x for x in rows if x[0] != bkey], key=lambda x: x[1]["PICK"]["chain"]["exp_days"])[0]
    arch = [(key, r) for key, r in rows if 38 <= r["PICK"]["single"]["pas"] <= 52 and key != bkey]
    if arch: picks["C sprint archetype (PICK pass 38-52 %, min PICK exp days)"] = min(arch, key=lambda x: x[1]["PICK"]["chain"]["exp_days"])[0]
    cheaper = [(key, r) for key, r in rows if r["PICK"]["chain"]["exp_days"] < B["PICK"]["chain"]["exp_days"] and key != bkey]
    if cheaper: picks["D cheapest that is faster than built on PICK"] = min(cheaper, key=lambda x: cst(k, x[1], "PICK"))[0]
    out.append(f"## {NAMES[k]}{' (PROXY $100-stop stream, directional)' if k in (25, 50) else ''}\n")
    out.append(f"Fees (first eval / reset, UNVERIFIED for 50K-150K): ${SL.FEES[k][0]:.0f} / ${SL.FEES[k][1]:.0f}.  Built row: {lab(dict(SL.BUILT[k], nbands=1, cbands=1), k) if False else 'N%d C%d brake built' % (SL.BUILT[k]['N'], SL.BUILT[k]['nc'])}.\n")
    for w in ("PICK", "JUDGE", "ALL"):
        out.append(f"**{w}** (starts {'2021-10..2023-12' if w=='PICK' else '2024-01..2026-10' if w=='JUDGE' else '2021-10..2026-10'})\n")
        out.append("| row |" + HDR.split("\n")[0][1:]); out.append("|---" + HDR.split("\n")[1])
        out.append(f"| BUILT |" + row(k, bkey, B, w)[1:])
        for nmk, key in picks.items():
            out.append(f"| {nmk.split(' ')[0]}: {lab(P(key), k)} |" + row(k, key, G[key], w)[1:])
        out.append("")
    # bootstrap on JUDGE, paired vs built
    dB, eB = arrays(k, bkey)
    out.append("Paired block bootstrap on JUDGE (block 120, 2000 resamples), expected days to first pass with resets (cap 250), sprint minus built:\n")
    out.append("| pick | built exp days (95% CI) | pick exp days (95% CI) | diff (pick-built) 95% CI | P(pick faster) | cost ratio (reset fees) | cost ratio (full re-buy) | WIN? |\n|---|---|---|---|---|---|---|---|")
    summary[k] = {}
    for nmk, key in picks.items():
        dA, eA = arrays(k, key)
        bs = SL.block_boot_diff(dA, eA, dB, eB)
        r = G[key]
        cr = cst(k, r, "JUDGE") / cst(k, B, "JUDGE"); cr2 = cst(k, r, "JUDGE", rebuy=True) / cst(k, B, "JUDGE", rebuy=True)
        win = bs["diff_ci"][1] < 0 and cr <= 1.5
        out.append(f"| {nmk.split(' ')[0]} | {B['JUDGE']['chain']['exp_days']:.0f} [{bs['b_ci'][0]:.0f}, {bs['b_ci'][1]:.0f}] | {r['JUDGE']['chain']['exp_days']:.0f} [{bs['a_ci'][0]:.0f}, {bs['a_ci'][1]:.0f}] | {bs['diff_mean']:+.0f} [{bs['diff_ci'][0]:+.0f}, {bs['diff_ci'][1]:+.0f}] | {bs['prob_a_lower']:.2f} | {cr:.2f} | {cr2:.2f} | {'WIN' if win else 'no'} |")
        summary[k][nmk.split(' ')[0]] = dict(key=key, boot=bs, cost_ratio=cr, cost_ratio_rebuy=cr2, win=bool(win), judge=r["JUDGE"], pick=r["PICK"], all=r["ALL"])
    summary[k]["BUILT"] = dict(key=bkey, judge=B["JUDGE"], pick=B["PICK"], all=B["ALL"])
    out.append("")
    # cost sensitivity for pick A and B (JUDGE)
    out.append("Cost sensitivity on JUDGE (exp cost to first pass; fee table x0.5 / x1 / x2; plus 'full re-buy' where every restart pays the first-eval price):\n")
    out.append("| row | x0.5 | x1 | x2 | full re-buy x1 |\n|---|---|---|---|---|")
    for nmk, key in [("BUILT", bkey)] + [(n.split(' ')[0], kk) for n, kk in picks.items()]:
        r = G[key]
        out.append(f"| {nmk} | ${cst(k, r, 'JUDGE', .5):.0f} | ${cst(k, r, 'JUDGE'):.0f} | ${cst(k, r, 'JUDGE', 2):.0f} | ${cst(k, r, 'JUDGE', rebuy=True):.0f} |")
    out.append("")
    # JUDGE-aware frontier (overfit upper bound, NOT a pick): fastest judge exp days with judge cost <= 1.5x built / <= 1.0x
    for lim in (1.0, 1.5):
        okj = [(key, r) for key, r in rows if cst(k, r, "JUDGE") <= lim * cst(k, B, "JUDGE") and key != bkey]
        if okj:
            kk, r = min(okj, key=lambda x: x[1]["JUDGE"]["chain"]["exp_days"])
            out.append(f"JUDGE-aware oracle (overfit upper bound, not a pick), cost <= {lim}x built: {lab(P(kk), k)}: JUDGE exp days {r['JUDGE']['chain']['exp_days']:.0f} vs built {B['JUDGE']['chain']['exp_days']:.0f}, pass {r['JUDGE']['single']['pas']:.1f}%, cost ${cst(k, r, 'JUDGE'):.0f} vs ${cst(k, B, 'JUDGE'):.0f}; on PICK it had exp days {r['PICK']['chain']['exp_days']:.0f} (built {B['PICK']['chain']['exp_days']:.0f})\n")
            summary[k][f"oracle_{lim}"] = dict(key=kk, judge=r["JUDGE"], pick=r["PICK"])
    # share of grid configs that beat built on days in BOTH eras
    both = sum(1 for key, r in rows if key != bkey and r["PICK"]["chain"]["exp_days"] < B["PICK"]["chain"]["exp_days"] and r["JUDGE"]["chain"]["exp_days"] < B["JUDGE"]["chain"]["exp_days"])
    bothc = sum(1 for key, r in rows if key != bkey and r["PICK"]["chain"]["exp_days"] < B["PICK"]["chain"]["exp_days"] and r["JUDGE"]["chain"]["exp_days"] < B["JUDGE"]["chain"]["exp_days"]
                and cst(k, r, "PICK") <= 1.5 * bc and cst(k, r, "JUDGE") <= 1.5 * cst(k, B, "JUDGE"))
    out.append(f"Grid: {len(rows) - 1} configs; faster than built on reset exp-days in BOTH eras: {both}; of those also cost <= 1.5x built in both eras: {bothc}.\n")
    summary[k]["grid_both_faster"] = both; summary[k]["grid_both_faster_cost_ok"] = bothc; summary[k]["grid_n"] = len(rows) - 1
print("\n".join(out))
json.dump(summary, open(HERE + "/summary.json", "w"), default=float, indent=1)
