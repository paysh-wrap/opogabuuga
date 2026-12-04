import json
R = json.load(open("stage3_results.json")); D = json.load(open("stage1_log.json")); L = D["log"]
import csv
with open("config_log.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["family", "config", "applies_to", "skipped_pick", "skipped_all", "pick_WR_gate", "pick_WR_N", "pick_WR_N_filt", "pick_WR_C", "pick_WR_C_filt", "d150_p60", "d150_p45", "d150_pass", "d100_p60", "d100_p45", "d100_pass"])
    for r in L:
        t = r["pick_trade"]; g = lambda k, x: round(r[k][x], 2) if k in r else ""
        w.writerow([r["fam"], r["name"], r["ap"], r["n_skipped_pick"], r["n_skipped_all"], r["wr_gate_pick"], round(t["N"]["wr0"], 1), t["N"]["wr1"] and round(t["N"]["wr1"], 1), round(t["C"]["wr0"], 1), t["C"]["wr1"] and round(t["C"]["wr1"], 1),
                    g("d150", "p60"), g("d150", "p45"), g("d150", "pass_"), g("d100", "p60"), g("d100", "p45"), g("d100", "pass_")])
f1 = lambda x: f"{x:+.1f}"
o = []
o.append("| filter (frozen on PICK) | plan | WR NOISE pick | WR NOISE judge | WR CANDACE pick | WR CANDACE judge | WR combined pick / judge | dP(<=60) judge [CI] | dP(<=45) judge | dPass judge [CI] | Holm p | WR gate | verdict |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in R:
    wr = r["wr"]
    ok = all(wr[w][s]["d"] >= -1e-9 for w in wr for s in wr[w])
    fmt = lambda w, s: f"{wr[w][s]['wr0']:.1f} -> {wr[w][s]['wr1']:.1f}"
    for k in ("150", "100"):
        j = r["plans"][k]["JUDGE"]
        speed = j["lo"][2] > 0 and j["d"][1] > 0 and j["d"][2] > 0
        passg = j["d"][0] >= 0 and j["lo"][0] >= -2
        holm = j["holm_p"] < 0.05
        why = [] 
        if not ok: why.append("win rate lower")
        if not speed: why.append("speed gate")
        if not passg: why.append("pass gate")
        if not holm: why.append("Holm")
        o.append(f"| {r['name']} | {k}K | {fmt('PICK','N')} | {fmt('JUDGE','N')} | {fmt('PICK','C')} | {fmt('JUDGE','C')} | {fmt('PICK','ALL')} / {fmt('JUDGE','ALL')} | {f1(j['d'][2])} [{j['lo'][2]:+.1f}, {j['hi'][2]:+.1f}] | {f1(j['d'][1])} | {f1(j['d'][0])} [{j['lo'][0]:+.1f}, {j['hi'][0]:+.1f}] | {j['holm_p']:.3f} | {'ok' if ok else 'FAIL'} | {'WIN' if not why else 'no: ' + ', '.join(why)} |")
open("table_top.md", "w").write("\n".join(o))
p = []
p.append("| filter | strategy | window | trades before -> after | WR before -> after | dWR [paired 95% CI] | expectancy $/micro before -> after |\n|---|---|---|---|---|---|---|")
for r in R:
    for w in ("PICK", "JUDGE"):
        for s in ("N", "C", "ALL"):
            v = r["wr"][w][s]
            p.append(f"| {r['name']} | {s} | {w} | {v['n0']} -> {v['n1']} | {v['wr0']:.1f} -> {v['wr1']:.1f} | {v['d']:+.2f} [{v['lo']:+.2f}, {v['hi']:+.2f}] | {v['e0']:.1f} -> {v['e1']:.1f} |")
open("table_wr.md", "w").write("\n".join(p))
q = ["| filter | plan | base P60 / P45 / pass (judge) | dP60 [CI] | dP45 [CI] | dPass [CI] | dP60 pick | dP45 pick |\n|---|---|---|---|---|---|---|---|"]
for r in R:
    for k in ("150", "100", "50", "25"):
        pl = r["plans"][k]; j = pl["JUDGE"]; lab = k + "K" + (" proxy" if pl.get("proxy") else "")
        q.append(f"| {r['name']} | {lab} | {j['base'][2]:.1f} / {j['base'][1]:.1f} / {j['base'][0]:.1f} | {j['d'][2]:+.1f} [{j['lo'][2]:+.1f}, {j['hi'][2]:+.1f}] | {j['d'][1]:+.1f} [{j['lo'][1]:+.1f}, {j['hi'][1]:+.1f}] | {j['d'][0]:+.1f} [{j['lo'][0]:+.1f}, {j['hi'][0]:+.1f}] | {pl['PICK']['d'][2]:+.1f} | {pl['PICK']['d'][1]:+.1f} |")
open("table_eval.md", "w").write("\n".join(q))
n_all = len(L); n_gate = sum(r["wr_gate_pick"] for r in L)
print(n_all, n_gate, sum("d150" in r for r in L)); print("\n".join(o))
