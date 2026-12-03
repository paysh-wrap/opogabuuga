"""YouTube-video strategy backtests (UNVERIFIED, Yahoo unrolled). Run: python3 yt_bt.py > yt_out.txt"""
import pandas as pd, numpy as np, json
from bt import load, stats, M, TICK
def hm(h,m=0): return h*60+m
def day_bars(n,iv):
    d=load(n,iv); d["date"]=d.index.tz_localize(None).normalize(); d["t"]=d.index.hour*60+d.index.minute
    d["wd"]=d.index.weekday; return d
def walk(bars,i0,side,stop,tgt,exit_t,fill_bar_check=True):
    """bars: list (t,o,h,l,c) ; returns exit px. stop first."""
    for j in range(i0,len(bars)):
        t,o,h,l,c=bars[j]
        if t>=exit_t: return o
        if side>0:
            if l<=stop: return stop
            if h>=tgt: return tgt
        else:
            if h>=stop: return stop
            if l<=tgt: return tgt
    return bars[-1][4]
def fin(sd,n,side,ent,stop,px):
    mult,cost=M[n]; r=abs(ent-stop); pnl=(px-ent)*side*mult-cost
    return (sd,pnl,pnl/(r*mult))
def ny_days(d):
    for dt,g in d.groupby("date"):
        if dt.weekday()>4: continue
        g=g[(g.t>=hm(9,30))&(g.t<hm(16,0))]
        if len(g)<60: continue
        yield dt,[(r.t,r.Open,r.High,r.Low,r.Close) for r in g.itertuples()]
def ema_filter(n):
    h=load(n,"1h"); e=h.Close.ewm(span=50,adjust=False).mean(); return h,e
def trend50(n,ts_by_date):
    h,e=ema_filter(n); return h,e
# ---------- NY strategies on 5m ----------
def dq_orb(n,rr,filt=False):
    d=day_bars(n,"5m"); out=[]
    if filt:
        h,e=ema_filter(n)
    for sd,b in ny_days(d):
        rg=[x for x in b if x[0]<hm(9,45)]; hi=max(x[2] for x in rg); lo=min(x[3] for x in rg)
        for k,x in enumerate(b):
            if x[0]<hm(9,45): continue
            c=x[4]; side=1 if c>hi else -1 if c<lo else 0
            if not side: continue
            if filt:
                ts=pd.Timestamp(sd).tz_localize("America/New_York")+pd.Timedelta(minutes=x[0])
                pos=h.index.searchsorted(ts-pd.Timedelta(hours=1),side="right")-1  # last 1h bar fully closed before ts (open<=ts-1h)
                if pos<0: break
                up=h.Close.iloc[pos]>e.iloc[pos]
                if up!=(side>0): break  # first break is against trend: no trade that day (video: only trade with trend)
            ent=c; stop=lo if side>0 else hi; r=abs(ent-stop)
            if r<=0: break
            tgt=ent+side*rr*r; px=walk(b,k+1,side,stop,tgt,hm(16,0)); out.append(fin(sd,n,side,ent,stop,px)); break
    return out
def fvg_find(b,rg_hi,rg_lo,start_t,end_t):
    """first 3-candle FVG (c1,c2,c3) with c3 index complete, one candle closing outside range in direction."""
    for k in range(2,len(b)):
        c1,c2,c3=b[k-2],b[k-1],b[k]
        if c3[0]<start_t or c3[0]>=end_t: continue
        if c3[3]>c1[2] and max(c1[4],c2[4],c3[4])>rg_hi and c2[4]>c2[1]: return k,1
        if c3[2]<c1[3] and min(c1[4],c2[4],c3[4])<rg_lo and c2[4]<c2[1]: return k,-1
    return None
def qx_first_candle(n,rr=2.0,cancel=hm(11,0),edge="near"):
    d=day_bars(n,"5m"); out=[]
    for sd,b in ny_days(d):
        rg=[x for x in b if x[0]<hm(9,45)]; hi=max(x[2] for x in rg); lo=min(x[3] for x in rg)
        f=fvg_find(b,hi,lo,hm(9,45),cancel)
        if not f: continue
        k,side=f; c1,c2,c3=b[k-2],b[k-1],b[k]
        if side>0: ent=c3[3] if edge=="near" else (c3[3]+c1[2])/2; stop=c1[3]
        else: ent=c3[2] if edge=="near" else (c3[2]+c1[3])/2; stop=c1[2]
        r=abs(ent-stop)
        if r<=0: continue
        tgt=ent+side*rr*r
        fi=None
        for j in range(k+1,len(b)):
            if b[j][0]>=cancel: break
            if (side>0 and b[j][3]<=ent) or (side<0 and b[j][2]>=ent): fi=j;break
        if fi is None: continue
        # fill bar: stop first, if gaps through stop counts as stop
        t,o,h,l,c=b[fi]
        if (side>0 and l<=stop) or (side<0 and h>=stop): px=stop
        else: px=walk(b,fi+1,side,stop,tgt,hm(16,0)) if not((side>0 and h>=tgt) or (side<0 and l<=tgt)) else tgt
        out.append(fin(sd,n,side,ent,stop,px))
    return out
def mz_5m_proxy(n,rr=2.0):
    d=day_bars(n,"5m"); out=[]
    for sd,b in ny_days(d):
        rg=[x for x in b if x[0]<hm(9,35)]; hi=max(x[2] for x in rg); lo=min(x[3] for x in rg)
        f=fvg_find(b,hi,lo,hm(9,40),hm(12,0))
        if not f: continue
        k,side=f; c1,c2,c3=b[k-2],b[k-1],b[k]
        brk=[x for x in (c1,c2,c3) if (x[4]>hi if side>0 else x[4]<lo)][0]
        ent=c3[4]; stop=brk[3] if side>0 else brk[2]; r=abs(ent-stop)
        if r<=0 or r*side*-1>0 and False: continue
        if (side>0 and stop>=ent) or (side<0 and stop<=ent): continue
        tgt=ent+side*rr*r; px=walk(b,k+1,side,stop,tgt,hm(16,0)); out.append(fin(sd,n,side,ent,stop,px))
    return out
def dey_orb(n,rr,entry="mid",ema=False,end=hm(12,0)):
    d=day_bars(n,"5m"); out=[]; 
    if ema: d["e200"]=d.Close.ewm(span=200,adjust=False).mean()
    e200={ (r.date,r.t):r.e200 for r in d.itertuples()} if ema else {}
    for sd,b in ny_days(d):
        rg=[x for x in b if x[0]<hm(9,45)]; hi=max(x[2] for x in rg); lo=min(x[3] for x in rg); mid=(hi+lo)/2; tk=TICK[n]
        for k,x in enumerate(b):
            if x[0]<hm(9,45) or x[0]>=end: continue
            c=x[4]; side=1 if c>hi else -1 if c<lo else 0
            if not side: continue
            if ema and ((c>e200[(sd,x[0])])!=(side>0)): break
            lvl=mid if entry=="mid" else (hi if side>0 else lo)
            stop=(lo-tk) if side>0 else (hi+tk); r=abs(lvl-stop)
            fi=None
            for j in range(k+1,len(b)):
                if b[j][0]>=end: break
                if (side>0 and b[j][3]<=lvl) or (side<0 and b[j][2]>=lvl): fi=j;break
            if fi is None: break
            t,o,h,l,cc=b[fi]; tgt=lvl+side*rr*r
            if (side>0 and l<=stop) or (side<0 and h>=stop): px=stop
            elif (side>0 and h>=tgt) or (side<0 and l<=tgt): px=tgt
            else: px=walk(b,fi+1,side,stop,tgt,hm(16,0))
            out.append(fin(sd,n,side,lvl,stop,px)); break
    return out
# ---------- Asia 18:00 ORB (jHEXI) ----------
def asia_orb(n,iv,rr,rng_end):
    """range = bars 18:00..rng_end (ET, evening); entries on close outside until 01:00; stop = range midpoint; flat 01:00; no Sunday sessions."""
    d=day_bars(n,"1h" if iv=="1h" else "5m"); out=[]
    dates=sorted(set(d.date)); 
    by={dt:g for dt,g in d.groupby("date")}
    for dt in dates:
        if dt.weekday()==6: continue  # Sunday 18:00 session excluded
        ev=by[dt][by[dt].t>=hm(18,0)]
        nd=dt+pd.Timedelta(days=1)
        mo=by[nd][by[nd].t<hm(1,0)] if nd in by else by[dt].iloc[0:0]
        if dt.weekday()==4: continue
        g=pd.concat([ev,mo]); 
        b=[(r.t-1440 if r.t>=hm(18,0) else r.t,r.Open,r.High,r.Low,r.Close) for r in g.itertuples()]
        rg=[x for x in b if x[0]<rng_end-1440]
        if len(rg)<(1 if iv=="1h" else 6): continue
        hi=max(x[2] for x in rg); lo=min(x[3] for x in rg); mid=(hi+lo)/2
        for k,x in enumerate(b):
            if x[0]<rng_end-1440: continue
            c=x[4]; side=1 if c>hi else -1 if c<lo else 0
            if not side: continue
            ent=c; stop=mid; r=abs(ent-stop)
            if r<=0 or (side>0 and stop>=ent) or (side<0 and stop<=ent): break
            tgt=ent+side*rr*r; px=walk(b,k+1,side,stop,tgt,hm(1,0)); out.append(fin(nd,n,side,ent,stop,px)); break
    return out
def split(tr,days):
    cut=days[int(len(days)*.65)]; return [t for t in tr if t[0]<cut],[t for t in tr if t[0]>=cut],cut
def row(name,sym,tr,days):
    a,b,cut=split(tr,days); s=stats(tr); i=stats(a); o=stats(b)
    return dict(strat=name,sym=sym,n=s["n"],win=s["win"],pf=s["pf"],net=s["net"],mdd=s["mdd"],isn=i["n"],ispf=i["pf"],isnet=i["net"],oosn=o["n"],oosw=o["win"],oospf=o["pf"],oosnet=o["net"],oosdd=o["mdd"],cut=str(cut.date()))
if __name__=="__main__":
    rows=[]; daily={}
    for n,sym in(("nq","MNQ"),("gc","MGC")):
        d5=day_bars(n,"5m"); days5=sorted(d for d in set(d5.date) if d.weekday()<5)
        d1=day_bars(n,"1h"); days1=sorted(d for d in set(d1.date) if d.weekday()<5)
        for rr in (1.5,2.0): 
            tr=dq_orb(n,rr); rows.append(row(f"DQ 15m ORB rr{rr}",sym,tr,days5)); daily[(n,f"DQ{rr}")]=tr
        tr=dq_orb(n,1.5,True); rows.append(row("DQ 15m ORB rr1.5 +1h EMA50",sym,tr,days5)); daily[(n,"DQf")]=tr
        for rr in (1.5,2.0): tr=qx_first_candle(n,rr); rows.append(row(f"QX first-candle FVG limit rr{rr}",sym,tr,days5)); daily[(n,f"QX{rr}")]=tr
        tr=qx_first_candle(n,2.0,edge="mid"); rows.append(row("QX FVG limit@mid rr2",sym,tr,days5))
        for rr in (1.5,2.0): tr=mz_5m_proxy(n,rr); rows.append(row(f"MZ 5m-proxy FVG rr{rr}",sym,tr,days5)); daily[(n,f"MZ{rr}")]=tr
        for ent in("mid","top"):
            for rr in (1.5,2.0):
                tr=dey_orb(n,rr,ent); rows.append(row(f"DEY 15m ORB retest@{ent} rr{rr}",sym,tr,days5)); daily[(n,f"DEY{ent}{rr}")]=tr
        tr=dey_orb(n,2.0,"mid",True); rows.append(row("DEY retest@mid rr2 +EMA200 5m",sym,tr,days5))
        for rr in (1.5,2.0,2.2):
            tr=asia_orb(n,"1h",rr,hm(19,0)+1440-1440 if False else hm(19,0)); rows.append(row(f"JH Asia ORB 1h-range(proxy) mid-stop rr{rr} [1h 2.4y]",sym,tr,days1))
            tr=asia_orb(n,"5m",rr,hm(18,30)); rows.append(row(f"JH Asia ORB 30m-range mid-stop rr{rr} [5m 70d]",sym,tr,days5))
    pd.DataFrame(rows).to_csv("yt_results.csv",index=False)
    import pickle; pickle.dump(daily,open("/tmp/claude-0/yt_daily.pkl","wb"))
    print(pd.DataFrame(rows).to_string())
