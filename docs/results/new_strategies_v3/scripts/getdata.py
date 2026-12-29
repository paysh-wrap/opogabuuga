"""Download Yahoo (keyless, no login) NQ=F / GC=F 60m + daily bars -> ../data/*.csv (UNVERIFIED continuous unrolled data)."""
import yfinance as yf, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
for t in ("NQ=F", "GC=F"):
    h = yf.download(t, interval="60m", period="730d", progress=False, auto_adjust=False)
    h.columns = [c[0] for c in h.columns]; h.index = h.index.tz_convert("America/New_York")
    h.to_csv(f"{D}/{t[:2]}_60m.csv"); print(t, "60m", len(h), h.index[0], h.index[-1])
    d = yf.download(t, interval="1d", period="max", progress=False, auto_adjust=False)
    d.columns = [c[0] for c in d.columns]; d.to_csv(f"{D}/{t[:2]}_1d.csv"); print(t, "1d", len(d))
