"""Rebuild the missing sim inputs from repo streams: fake days.pkl (dates = union of all stream dates, price level per day from CANDACE entries)
and the NOISE $100-stop stream cache. Output dir = argv[1] (scratch)."""
import sys, os, glob, pickle, numpy as np, pandas as pd
R = "/home/user/opogabuuga/docs/results/"; out = sys.argv[1]; os.makedirs(out + "/streams", exist_ok=True)
ds = set(); px = {}
for f in glob.glob(R + "session19/refine/streams_noise_R*.csv") + glob.glob(R + "session20/strategy_review/streams_*.csv") + [R + "pass_faster_100/streams_noise_stop100.csv"]:
    ds |= set(pd.read_csv(f).d)
c = pd.read_csv(R + "pass_faster_c125/streams_candace_base.csv"); ds |= set(c.day)
cd = pd.read_csv(R + "new_strategies/candace_trade_more/days.csv"); 
for col in cd.columns[:1]: ds |= set(cd[col].astype(str))
ds = sorted(d for d in ds if "2021-10-01" <= d <= "2026-10-30")
pxs = pd.Series({d: e for d, e in zip(c.day, c.entry)}).reindex(ds).ffill().bfill()
D = [(d, {"open": np.full(400, float(pxs[d]))}) for d in ds]
pickle.dump((D, None), open(out + "/days.pkl", "wb"))
pd.read_csv(R + "pass_faster_100/streams_noise_stop100.csv").to_csv(out + "/streams/noise_s100_l100_m3_x.csv", index=False)
print(len(ds), "days", ds[0], ds[-1])
