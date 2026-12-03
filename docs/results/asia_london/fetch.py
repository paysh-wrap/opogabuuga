import yfinance as yf, sys
for s,n in (("GC=F","gc"),("NQ=F","nq")):
    for iv,p in (("1h","730d"),("5m","60d")):
        d=yf.download(s,period=p,interval=iv,auto_adjust=False,progress=False,multi_level_index=False)
        d.index=d.index.tz_convert("America/New_York") if d.index.tz else d.index.tz_localize("UTC").tz_convert("America/New_York")
        d.to_csv(f"{n}_{iv}.csv"); print(n,iv,len(d),d.index[0],d.index[-1])
