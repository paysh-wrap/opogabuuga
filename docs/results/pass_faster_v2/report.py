import json, pandas as pd
R = json.load(open("results.json")); R_ = "/home/user/opogabuuga/docs/results/"
n = pd.read_csv(R_ + "pass_faster_100/streams_noise_stop100.csv"); c = pd.read_csv(R_ + "pass_faster_c125/streams_candace_base.csv")
print(f"WINRATE per trade: NOISE $100 stop {100*(n.pnl>0).mean():.1f}% ({len(n)}), CANDACE {100*(c.p1>0).mean():.1f}% ({len(c)}); unchanged by every lever below (levers change size/skips only, except day lock which skips later trades)")
for k in (25, 50, 100, 150):
    rs = [r for r in R if r["k"] == k and r["dll"]]; b = rs[0]
    print(f"\n## {k}K (built-row proxy: {'$100-stop NOISE' if k<100 else 'exact'})")
    print("| lever | pass ALL/J | p45 ALL/J | p60 ALL/J | med ALL/J | reset-now first-pass med/p60 ALL | stagger 3x10 p60 ALL/J |")
    print("|---|---|---|---|---|---|---|")
    for r in rs:
        f = lambda w, x: f"{r[w][x]}"
        s3 = r["stag3x10_ALL"]; s3j = r["stag3x10_JUDGE"]
        print(f"| {r['name']} | {f('ALL','pass')}/{f('JUDGE','pass')} | {f('ALL','p45')}/{f('JUDGE','p45')} | {f('ALL','p60')}/{f('JUDGE','p60')} | {f('ALL','med')}/{f('JUDGE','med')} | {r['reset_ALL']['med'] if r['reset_ALL'] else '-'}/{r['reset_ALL']['p60'] if r['reset_ALL'] else '-'} | {s3['p60'] if s3 else '-'}/{s3j['p60'] if s3j else '-'} |")
    print("\nbeat BASE on p60 in BOTH eras with pass >= base in both:")
    for r in rs[1:]:
        if r["name"].startswith("consoff"): continue
        ok = all(r[w]["p60"] > b[w]["p60"] and r[w]["pass"] >= b[w]["pass"] - 0.05 for w in ("ALL", "JUDGE"))
        if ok: print("  YES", r["name"], r["ALL"], r["JUDGE"])
for r in R:
    if not r["dll"]: print("\nDLL OFF", r["name"], r["ALL"], r["JUDGE"])
b = [r for r in R if r["k"]==25 and r["name"]=="BASE"][0]; print("25K DLL ON BASE", b["ALL"], b["JUDGE"])
print("\nSTAGGER/RESET costs (ALL), per plan base:")
for k in (25,50,100,150):
    b=[r for r in R if r["k"]==k and r["name"]=="BASE"][0]
    print(k,"reset",b["reset_ALL"],"\n   stag2x10",b["stag2x10_ALL"],"\n   stag3x10",b["stag3x10_ALL"],"\n   stag5x10",b["stag5x10_ALL"],"\n   judge stag3x10",b["stag3x10_JUDGE"])
