import pandas as pd, numpy as np
from bt import load, stats, M
from yt_bt import day_bars, hm, fin, ny_days, row, walk
def london(n,iv,r0,rr=2.5,be=1.5,cap=0.006,lo_pct=0.30,hi_pct=1.60,exit_t=hm(16,0)):
    d=day_bars(n,iv); by={k:g for k,g in d.groupby("date")}; out=[]
    for dt in sorted(by):
        if dt.weekday()>4: continue
        pv=dt-pd.Timedelta(days=1)
        if r0==hm(20,0):
            if pv not in by or pv.weekday()==4: continue
            ev=by[pv][by[pv].t>=hm(20,0)]
        else: ev=by[dt].iloc[0:0]
        mo=by[dt][(by[dt].t>=(0 if r0==hm(20,0) else r0))&(by[dt].t<hm(3,0))]
        g=pd.concat([ev,mo]); 
        if len(g)<3: continue
        hi=g.High.max(); lo=g.Low.min(); px0=g.Close.iloc[-1]; pct=100*(hi-lo)/px0
        if not(lo_pct<=pct<=hi_pct): continue
        day=by[dt]; b=[(r.t,r.Open,r.High,r.Low,r.Close) for r in day[(day.t>=hm(3,0))&(day.t<=hm(16,45))].itertuples()]
        for k,x in enumerate(b):
            t,o,h,l,c=x; ub=h>hi; db=l<lo
            if not(ub or db): continue
            side=1 if ub and not db else -1 if db and not ub else (1 if abs(o-hi)<abs(o-lo) else -1)
            ent=hi if side>0 else lo; stop=lo if side>0 else hi
            r=abs(ent-stop); mx=cap*ent
            if r>mx: r=mx; stop=ent-side*r
            if ub and db: out.append(fin(dt,n,side,ent,stop,stop)); break
            tgt=ent+side*rr*r; cur=stop; moved=False; px=None
            # same bar after entry: stop/target check after entry (conservative: stop first)
            for j in range(k,len(b)):
                t,o,h,l,c=b[j]
                if t>=exit_t: px=o if j>k else c; break
                if side>0:
                    if l<=cur: px=cur;break
                    if h>=tgt: px=tgt;break
                    if not moved and h>=ent+be*r: cur=ent;moved=True
                else:
                    if h>=cur: px=cur;break
                    if l<=tgt: px=tgt;break
                    if not moved and l<=ent-be*r: cur=ent;moved=True
            if px is None: px=b[-1][4]
            out.append(fin(dt,n,side,ent,stop,px)); break
    return out
def fc_orb(n,rr):
    d=day_bars(n,"5m"); out=[]
    for sd,b in ny_days(d):
        x=b[0]; 
        if x[0]!=hm(9,30) or len(b)<3: continue
        side=1 if x[4]>x[1] else -1 if x[4]<x[1] else 0
        if not side: continue
        ent=b[1][1]; stop=x[3] if side>0 else x[2]; r=abs(ent-stop)
        if r<=0 or (side>0 and stop>=ent) or (side<0 and stop<=ent): continue
        tgt=ent+side*rr*r; px=walk(b,1,side,stop,tgt,hm(16,0)); out.append(fin(sd,n,side,ent,stop,px))
    return out
def cons(tr):
    p=pd.Series({}) if not tr else pd.Series([t[1] for t in tr]); 
    if not len(p) or p.sum()<=0: return "n/a"
    return f"max day {100*p.max()/p.sum():.0f}% of net; days>$475: {(p>475).sum()}"
rows=[];ex=[]
for n,sym in(("gc","MGC"),("nq","MNQ")):
    d5=day_bars(n,"5m"); days5=sorted(d for d in set(d5.date) if d.weekday()<5)
    d1=day_bars(n,"1h"); days1=sorted(d for d in set(d1.date) if d.weekday()<5)
    for r0,lab in((hm(20,0),"20:00-03:00"),(0,"00:00-03:00")):
        tr=london(n,"1h",r0); rows.append(row(f"A London brk {lab} 2.5R BE1.5 [1h 2.4y]",sym,tr,days1)); ex.append((sym,lab,"1h",cons(tr)))
        tr=london(n,"5m",r0,exit_t=hm(16,40)); rows.append(row(f"A London brk {lab} 2.5R BE1.5 [5m 70d]",sym,tr,days5))
    for rr in(10,2): 
        tr=fc_orb(n,rr); rows.append(row(f"B first-candle ORB rr{rr} [5m 70d]",sym,tr,days5)); ex.append((sym,f"B rr{rr}","5m",cons(tr)))
r=pd.DataFrame(rows); r.to_csv("yt_results2.csv",index=False)
t="| Sym | Strategy | n | win% | PF | net $/micro | maxDD $ | IS n / PF / net$ | OOS n / win% / PF / net$ / DD$ |\n|---|---|---|---|---|---|---|---|---|\n"
for _,x in r.iterrows(): t+=f"| {x.sym} | {x.strat} | {x.n} | {x.win} | {x.pf} | {x.net:+.0f} | {x.mdd} | {x.isn} / {x.ispf} / {x.isnet:+.0f} | {x.oosn} / {x.oosw} / {x.oospf} / {x.oosnet:+.0f} / {x.oosdd} |\n"
print(t); print(ex)
open("/tmp/claude-0/tbl2.md","w").write(t)
