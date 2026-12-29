"""Checks on the RSI5 tilt: (a) uniform size-up controls (frontier test), (b) paper-sign RSI5 tilt, (c) ALL-window paired CI, (d) day counts. Run like tilt_stage.py."""
import json, numpy as np, pandas as pd, tiltlib as TL, filterlib as FL, importlib.util as iu
sp = iu.spec_from_file_location("s3", FL.HERE + "/stage3.py"); S3 = iu.module_from_spec(sp); sp.loader.exec_module(S3)
f = TL.feats(); cf = {n: fn for _, n, fn in TL.tilts()}
def allw(S, r):
    o, n = r["out"], r["ses"]; L = len(o); p = (o == S.OUT_PASS); lo, hi = 0, L - 60
    return np.vstack([p, p & (n <= 45), p & (n <= 60)]).astype(float)[:, lo:hi] * 100
out = []
for k in (100, 150):
    Sb, rb = TL.run(k)
    cases = {"RSI5<30 x0.5, >70 x1.5 (frozen)": cf["RSI5<30 x0.5, >70 x1.5"], "RSI5 paper-sign <30 x1.5, >70 x0.5": cf["RSI5<30 x1.5, >70 x0.5"]}
    for m in (1.1, 1.2, 1.25, 1.5): cases[f"uniform NOISE x{m} every day"] = (lambda f, m=m: np.full(len(f), m))
    for nm, fn in cases.items():
        mult = TL.mult_array(Sb, f, fn); S, r = TL.run(k, mult)
        row = dict(plan=k, name=nm, mean_mult=float(np.mean(mult)), up_days=int(sum(x > 1 for x in mult)), down_days=int(sum(x < 1 for x in mult)))
        for wn in ("PICK", "JUDGE"):
            a0, a1 = S3.starts(Sb, rb, wn), S3.starts(S, r, wn); pt, bs = S3.paired(a0, a1)
            row[wn] = dict(pass_=a1[0].mean(), p45=a1[1].mean(), p60=a1[2].mean(), d=pt.tolist(), lo=np.percentile(bs, 2.5, axis=1).tolist())
        a0, a1 = allw(Sb, rb), allw(S, r); pt, bs = S3.paired(a0, a1)
        row["ALL"] = dict(pass_=a1[0].mean(), p60=a1[2].mean(), d=pt.tolist(), lo=np.percentile(bs, 2.5, axis=1).tolist())
        out.append(row); print(k, nm, "mean m %.2f" % row["mean_mult"], "JUDGE pass %.1f p60 %.1f d" % (row["JUDGE"]["pass_"], row["JUDGE"]["p60"]), [round(x, 1) for x in row["JUDGE"]["d"]], "ALL d", [round(x, 1) for x in row["ALL"]["d"]], "lo", [round(x, 1) for x in row["ALL"]["lo"]])
json.dump(out, open(FL.HERE + "/tilt_checks.json", "w"), default=float, indent=1)
