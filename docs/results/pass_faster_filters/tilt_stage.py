"""Tilt follow-up. Stage A: every tilt/skip config on PICK (150K, 100K) -> freeze <=5 (written to tilt_frozen.json BEFORE any judge number is computed). Stage B: judge test, paired block bootstrap, Holm.
Run from backend/: PYTHONPATH=/home/user/opogabuuga/docs/results/pass_faster_filters:. python3 tilt_stage.py"""
import json, numpy as np, pandas as pd, tiltlib as TL, filterlib as FL
import importlib.util as iu
def _imp(n):
    sp = iu.spec_from_file_location(n + '_mine', FL.HERE + '/' + n + '.py'); m = iu.module_from_spec(sp); sp.loader.exec_module(m); return m
stage1 = _imp('stage1'); S3 = _imp('stage3')
f = TL.feats(); S0 = FL.make_sim(150); T = FL.base_streams(S0).join(f[["rsi5", "trendday", "opex"]], on="d")
T["trendday"] = T.trendday.fillna(False).astype(bool); T["opex"] = T.opex.astype(bool)
SKIPS = [("rsi5_skip", "skip NOISE RSI5>80", lambda T: T.rsi5 > 80), ("trendday_skip", "skip NOISE after prior trend-day", lambda T: T.trendday), ("opex_skip", "skip NOISE on 3rd-Friday opex", lambda T: T.opex)]
base = {k: TL.run(k) for k in (150, 100)}
bm = {k: stage1.metrics(*base[k], "PICK") for k in base}
print("built PICK", {k: {x: round(v, 1) for x, v in m.items()} for k, m in bm.items()})
cfgs = []   # (fam, name, kind, payload)
for fam, nm, fn in TL.tilts(): cfgs.append((fam, nm, "tilt", fn))
for fam, nm, fn in SKIPS: cfgs.append((fam, nm, "skip", fn))
log = []
for fam, nm, kind, fn in cfgs:
    rec = dict(fam=fam, name=nm, kind=kind)
    if kind == "tilt":
        rec["n_changed_days"] = int((np.abs(np.asarray(fn(f), float) - 1) > 1e-9).sum()); wr_ok = True
        runs = {k: (lambda k=k: TL.run(k, TL.mult_array(base[k][0], f, fn)))() for k in (150, 100)}
    else:
        sk = fn(T).fillna(False).values & (T.strat == "N").values; keep = pd.Series(~sk, index=T.index); pick = pd.Series((T.d <= "2023-12-31").values, index=T.index)
        ts = stage1.trade_stats(T, keep, pick); wr_ok = all(ts[s]["wr1"] >= ts[s]["wr0"] - 1e-9 for s in ("N", "C", "ALL")); rec["wr_gate_pick"] = bool(wr_ok); rec["skipped_pick"] = int((sk & pick.values).sum())
        kn = set(T[keep & (T.strat == "N")].i); kc = set(T[T.strat == "C"].i)
        runs = {k: TL.run(k, None, kn, kc) for k in (150, 100)} if wr_ok else {}
    for k, (S, r) in runs.items():
        m = stage1.metrics(S, r, "PICK"); rec[f"d{k}"] = {x: m[x] - bm[k][x] for x in m}
    log.append(rec)
json.dump(log, open(FL.HERE + "/tilt_stageA_log.json", "w"), default=float, indent=0)
ok = [r for r in log if "d150" in r and r["d150"]["p60"] > 0 and r["d100"]["p60"] > 0 and r["d150"]["pass_"] >= 0 and r["d100"]["pass_"] >= 0]
for r in ok: r["sc"] = (r["d150"]["p60"] + r["d100"]["p60"]) / 2
best = {}
for r in sorted(ok, key=lambda r: -r["sc"]): best.setdefault(r["fam"], r)
frozen = sorted(best.values(), key=lambda r: -r["sc"])[:5]
json.dump([dict(name=r["name"], fam=r["fam"], kind=r["kind"], pick_d150=r["d150"], pick_d100=r["d100"]) for r in frozen], open(FL.HERE + "/tilt_frozen.json", "w"), indent=1, default=float)
print(len(log), "configs;", len(ok), "qualify on PICK;", "frozen:", [r["name"] for r in frozen])
# ---------------- stage B
cf = {c[1]: c for c in cfgs}
res = []
for fr in frozen:
    fam, nm, kind, fn = cf[fr["name"]]; rec = dict(name=nm, kind=kind, plans={})
    if kind == "tilt": kn = kc = None
    else:
        sk = fn(T).fillna(False).values & (T.strat == "N").values; keep = pd.Series(~sk, index=T.index); kn = set(T[keep & (T.strat == "N")].i); kc = set(T[T.strat == "C"].i)
        rec["wr"] = {w: {s: S3.wr_paired(T, keep, sel, s) for s in ("N", "C", "ALL")} for w, sel in (("PICK", pd.Series((T.d <= "2023-12-31").values, index=T.index)), ("JUDGE", pd.Series((T.d >= "2024-01-01").values, index=T.index)))}
    for k in (150, 100, 50, 25):
        proxy = k in (50, 25)
        Sb, rb = (TL.run(k, proxy=True) if proxy else base[k])
        S, r = TL.run(k, TL.mult_array(Sb, f, fn) if kind == "tilt" else None, kn, kc, proxy=proxy)
        P = {}
        for wn in ("PICK", "JUDGE"):
            a0, a1 = S3.starts(Sb, rb, wn), S3.starts(S, r, wn); pt, bs = S3.paired(a0, a1)
            P[wn] = dict(base=a0.mean(axis=1).tolist(), d=pt.tolist(), lo=np.percentile(bs, 2.5, axis=1).tolist(), hi=np.percentile(bs, 97.5, axis=1).tolist(), p_p60=float((1 + (bs[2] <= 0).sum()) / (S3.B_ + 1)))
        rec["plans"][k] = P
    res.append(rec)
tests = [(i, k, rec["plans"][k]["JUDGE"]["p_p60"]) for i, rec in enumerate(res) for k in (150, 100)]
order = sorted(tests, key=lambda t: t[2]); m = len(order); run_ = 0.0
for j, (i, k, p) in enumerate(order):
    run_ = max(run_, min(1.0, (m - j) * p)); res[i]["plans"][k]["JUDGE"]["holm_p"] = run_
json.dump(res, open(FL.HERE + "/tilt_stageB_results.json", "w"), default=float, indent=1)
print("done")
