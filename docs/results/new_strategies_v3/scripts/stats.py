"""Extra tests for the frozen configs: daily-P&L correlation with NOISE+CANDACE, combined per-trade win rate with/without the leg, bootstrap CI, 2x costs, half-year stability."""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E, legsim as LS
OUT = E.HERE + "/../data/"; scr = json.load(open(OUT + "screen_out.json")); MID = "2025-09-29"; START = "2024-07-16"; END = "2026-10-30"
S = LS.load_sim(150); c0 = LS.mkcfg(S, 150); base = S.build_days(c0)
DATES = S.DATES
def occ(days_events, d_from, d_to):
    """one-position replay: returns list of (day, kind, win, R, net_or_None)"""
    taken = []
    for di, d in enumerate(DATES):
        if d < d_from or d > d_to: continue
        free = -1.0
        for ev in sorted(days_events[di], key=lambda x: (x[0], x[2])):
            if ev[0] <= free: continue
            free = ev[1]
            if ev[2] == 0: win, R = ev[3] > 0, ev[3] / ev[5]
            elif ev[2] == 2: win, R = ev[3] * 2 - 2 > 0, ev[3] / ev[4]
            else: win, R = (ev[3] * 2 - 2) > 0, (ev[3] * 2 - 2) / (ev[4] * 2 + 2)
            taken.append((d, ev[2], bool(win), float(R)))
    return pd.DataFrame(taken, columns=["day", "kind", "win", "R"])
res = {}
for key, v in scr.items():
    if v["frozen"] is None: continue
    cand, mkt = key.split("|"); tr = pd.read_csv(OUT + f"trades_{cand}_{mkt}.csv"); cfg = v["rows"][v["frozen"]]["cfg"]
    o = {"cfg": cfg}
    # --- daily R correlation (all days in the leg-data span, zeros where no trade), main = NOISE+CANDACE as taken without the leg
    mb = occ(base, START, END); dm = mb.groupby("day").R.sum()
    tl = tr.copy(); tl["R"] = tl.net / tl.risk; dl = tl.groupby("day").R.sum()
    idx = [d for d in DATES if START <= d <= END]
    a = pd.Series(0.0, index=idx); b = pd.Series(0.0, index=idx); a.update(dm); b.update(dl)
    both = [d for d in idx if d in dm.index and d in dl.index]
    o["corr_all"] = dict(pearson=float(a.corr(b)), spearman=float(a.rank().corr(b.rank())), n_days=len(idx))
    o["corr_both_traded"] = dict(n=len(both), pearson=float(np.corrcoef(dm[both], dl[both])[0, 1]) if len(both) > 3 else None)
    # --- combined per-trade win rate with / without the leg
    for mode in ("end", "start"):
        S.LEGEV["t"] = LS.leg_events(tr, mode); cl = LS.mkcfg(S, 150, leg="t"); wl = S.build_days(cl)
        for w, (d0, d1) in dict(ALL=(START, END), JUDGEh=("2025-09-30", END)).items():
            b0 = occ(base, d0, d1); b1 = occ(wl, d0, d1)
            o[f"wr_{mode}_{w}"] = dict(base=float(100 * b0.win.mean()), with_leg=float(100 * b1.win.mean()), n_base=len(b0), n_with=len(b1), leg_taken=int((b1.kind == 4).sum()),
                                       main_lost=int(len(b0) - (b1.kind != 4).sum()), leg_wr=float(100 * b1[b1.kind == 4].win.mean()) if (b1.kind == 4).any() else None)
    # --- judge window stats of the leg itself
    j = tr[tr.day > v['mid']]; p = tr[tr.day <= v['mid']]
    rng = np.random.default_rng(1); bs = [j.net.sample(len(j), replace=True, random_state=int(rng.integers(1e9))).mean() for _ in range(2000)]
    o["judge_exp_ci95"] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    o["judge_t"] = float(j.net.mean() / (j.net.std() / np.sqrt(len(j)))) if len(j) > 2 else None
    ex = j.risk * 0 + (E.MK[mkt]["fee"] + 2 * E.MK[mkt]["tick"] * E.MK[mkt]["mult"])         # a 2nd full cost round
    n2 = j.net - ex; o["judge_pf_2x_cost"] = float(n2[n2 > 0].sum() / -n2[n2 < 0].sum())
    o["judge_payoff"] = dict(avg_win=float(j.net[j.net > 0].mean()), avg_loss=float(j.net[j.net < 0].mean()), med_risk=float(j.risk.median()), p90_risk=float(j.risk.quantile(.9)), max_risk=float(j.risk.max()))
    tr["q"] = pd.PeriodIndex(pd.to_datetime(tr.day), freq="Q").astype(str)
    o["by_quarter"] = {q: dict(n=len(g), pf=float(g.net[g.net > 0].sum() / max(-g.net[g.net < 0].sum(), 1e-9)), win=float(100 * (g.net > 0).mean()), net=float(g.net.sum())) for q, g in tr.groupby("q")}
    o["by_side"] = {str(s): dict(n=len(g), win=float(100 * (g.net > 0).mean()), net=float(g.net.sum())) for s, g in j.groupby("side")}
    res[key] = o
    print(key, json.dumps({k: o[k] for k in ("corr_all", "corr_both_traded", "judge_t", "judge_exp_ci95", "judge_pf_2x_cost", "wr_end_JUDGEh", "wr_start_JUDGEh", "wr_end_ALL")}, default=float))
json.dump(res, open(OUT + "stats_out.json", "w"), default=float, indent=0)
