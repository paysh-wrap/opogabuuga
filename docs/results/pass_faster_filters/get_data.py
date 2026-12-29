"""Download DAILY bars (no intraday, no login) via yfinance to data/. QQQ used for RTH open/gap/trend (NQ=F daily bar opens at 18:00 ET so its gap is meaningless)."""
import yfinance as yf, os
D = os.path.dirname(os.path.abspath(__file__)) + "/data/"
for t in ("QQQ", "NQ=F", "^VIX", "^VXN", "GC=F"):
    d = yf.download(t, start="2021-06-01", end="2026-11-15", progress=False, auto_adjust=False)
    d.columns = [c[0] for c in d.columns]; d.to_csv(D + t.replace("^", "").replace("=", "") + ".csv"); print(t, len(d), d.index.min(), d.index.max())
