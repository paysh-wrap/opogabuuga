"""Stage 1 (PICK window only, starts 2021-10..2023-12): trade-level stats + win-rate gate + eval sim on built 150K/100K. Logs EVERY config. Judge data never read here.
Run from backend/: PYTHONPATH=/home/user/opogabuuga/docs/results/pass_faster_filters:. python3 stage1.py"""
import json, numpy as np, pandas as pd, filterlib as FL
PICK_END = "2023-12-31"


def metrics(S, r, win):
    o, n, sl = S.window_view(r, win)
    if win == "PICK": lim = S.P1 - 60 + 1       # starts with >=60 sessions left inside the window
    else: lim = len(o) - 60
    o, n = o[:lim] if win == "PICK" else o[:lim], n[:lim]
    p = o == S.OUT_PASS
    return dict(pass_=100 * p.mean(), p45=100 * (p & (n <= 45)).mean(), p60=100 * (p & (n <= 60)).mean())


def trade_stats(T, keep, sel):
    d = {}
    for nm, m in (("N", T.strat == "N"), ("C", T.strat == "C"), ("ALL", T.strat != "")):
        a = T[m & sel]; b = a[keep[a.index]]
        d[nm] = dict(n0=len(a), n1=len(b), wr0=100 * a.win.mean(), wr1=100 * b.win.mean() if len(b) else None, e0=a.u.mean(), e1=b.u.mean() if len(b) else None)
    return d


if __name__ == "__main__":
    S0 = FL.make_sim(150); T = FL.base_streams(S0)
    pick = (T.d <= PICK_END).values
    base = {k: metrics(*(lambda S_r: (S_r[0], S_r[1], "PICK"))(FL.run_plan(k)[:2])) for k in (150, 100)}
    print("built PICK metrics", base)
    log = []
    for (fam, nm, ap, skip) in FL.configs():
        sk = skip(T).fillna(False).values & T.strat.isin(list(ap)).values
        keep = pd.Series(~sk, index=T.index)
        ts = trade_stats(T, keep, pd.Series(pick, index=T.index))
        ok_wr = all(ts[s]["wr1"] is not None and ts[s]["wr1"] >= ts[s]["wr0"] - 1e-9 for s in ("N", "C", "ALL"))
        rec = dict(fam=fam, name=nm, ap=ap, pick_trade=ts, wr_gate_pick=bool(ok_wr), n_skipped_pick=int((sk & pick).sum()), n_skipped_all=int(sk.sum()))
        if ok_wr and ts["N"]["n1"] >= 100 and ts["C"]["n1"] >= 40:
            kn = set(T[keep & (T.strat == "N")].i); kc = set(T[keep & (T.strat == "C")].i)
            for k in (150, 100):
                S, r = FL.run_plan(k, kn, kc)
                rec[f"pick{k}"] = metrics(S, r, "PICK")
        log.append(rec)
    for rec in log:
        for k in (150, 100):
            if f"pick{k}" in rec:
                m, b = rec[f"pick{k}"], base[k]; rec[f"d{k}"] = {x: m[x] - b[x] for x in m}
    json.dump(dict(base=base, log=log), open(FL.HERE + "/stage1_log.json", "w"), default=float, indent=0)
    n_ok = sum(r["wr_gate_pick"] for r in log); n_ev = sum("pick150" in r for r in log)
    print(len(log), "configs tried;", n_ok, "pass the pick win-rate gate;", n_ev, "evaluated in the eval sim")
