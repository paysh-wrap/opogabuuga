import pandas as pd, numpy as np, itertools, sys
M={"gc":(10.0,3.6),"nq":(2.0,2.0)}  # $/pt, round-trip cost incl slippage
def load(n,iv):
    d=pd.read_csv(f"{n}_{iv}.csv",index_col=0); d.index=pd.to_datetime(d.index,utc=True).tz_convert("America/New_York")
    return d[["Open","High","Low","Close"]].dropna()
def tm(ix): return ix.hour*60+ix.minute
def hm(s): h,m=s.split(":"); return int(h)*60+int(m)
def sess_day(ix): # trading day id: bars >=18:00 belong to next date
    return (ix+pd.Timedelta(hours=6)).normalize().tz_localize(None)
def sim(bars,i0,side,entry,stop,tgt,exit_t):
    """walk bars from i0; stop first. exit at open of first bar with time>=exit_t (or last of day)."""
    for j in range(i0,len(bars)):
        t,o,h,l,c=bars[j]
        if t>=exit_t and not (t>=hm("18:00")): return o
        if side>0:
            if l<=stop: return stop
            if h>=tgt: return tgt
        else:
            if h>=stop: return stop
            if l<=tgt: return tgt
    return bars[-1][4]
TICK={"gc":0.1,"nq":0.25}; ATR={}; EMA={}
def prep(n,d):
    pc=d.Close.shift(); tr=pd.concat([d.High-d.Low,(d.High-pc).abs(),(d.Low-pc).abs()],axis=1).max(axis=1)
    at=tr.rolling(14).mean(); em=d.Close.ewm(span=200,adjust=False).mean()
    sd=sess_day(d.index); t=tm(d.index); ATR[n]={}; EMA[n]={}
    for i in range(len(d)):
        if t[i]==hm("01:00"): ATR[n][sd[i]]=at.iloc[i]   # last bar before 02:00
        EMA[n][(sd[i],t[i])]=em.iloc[i-1] if i else None # EMA known before this bar closes
def run(df,n,cand,stopmode,rr,iv):
    mult,cost=M[n]; df=df.copy(); df["sd"]=sess_day(df.index); df["t"]=tm(df.index)
    out=[]
    for sd,g in df.groupby("sd"):
        if sd.weekday()>4: continue
        g=g.sort_values("t") if False else g
        b=[(r.t,r.Open,r.High,r.Low,r.Close) for r in g.itertuples()]
        T=g["t"].values
        def win(a,z): # bars with a<=t<z in session-order (evening bars before morning)
            a=hm(a) if isinstance(a,str) else a; z=hm(z) if isinstance(z,str) else z
            def k(t): return t-1440 if t>=hm("18:00") else t
            return [x for x in b if k(a)<=k(x[0])<k(z)]
        def after(z): 
            z=hm(z) if isinstance(z,str) else z
            def k(t): return t-1440 if t>=hm("18:00") else t
            return [x for x in b if k(x[0])>=k(z)]
        trade=None
        if cand in(6,7,8):
            if iv!="1h": continue
            ar=win("19:00","02:00")
            if len(ar)<5: continue
            hi=max(x[2] for x in ar); lo=min(x[3] for x in ar); rg=hi-lo
            a14=ATR[n].get(sd)
            if a14 is None or not(0.3*a14<=rg<=1.5*a14) or rg<=0: continue
            tick=TICK[n]
            for x in win("02:00","05:00"):
                t,o,h,l,c=x; idx=b.index(x)+1; e=EMA[n].get((sd,t))
                if cand==6:
                    if h>hi and c<hi: side=-1; stop=h+2*tick
                    elif l<lo and c>lo: side=1; stop=l-2*tick
                    else: continue
                    ent=c; r=abs(ent-stop)
                    if r<=0: continue
                    tg=lo if side<0 else hi
                    if abs(tg-ent)>rr*r: tg=ent+side*rr*r
                    if abs(tg-ent)<1.75*r: continue
                    trade=(side,ent,stop,tg,idx,r); break
                else:
                    if e is None: continue
                    if c>hi: side=1
                    elif c<lo: side=-1
                    else: continue
                    agree=(c>e)==(side>0)
                    if (cand==7)!=agree: continue
                    ent=c; stop=(hi+lo)/2 if stopmode=="mid" else (lo if side>0 else hi)
                    r=abs(ent-stop)
                    if r<=0: continue
                    trade=(side,ent,stop,ent+side*rr*r,idx,r); break
        elif cand in(1,2):
            ar=win("18:00","02:00")
            if len(ar)<(6 if iv=="1h" else 60): continue
            hi=max(x[2] for x in ar); lo=min(x[3] for x in ar); rg=hi-lo
            if rg<=0: continue
            scan=win("02:00","06:00"); end=hm("08:00")
            for x in scan:
                t,o,h,l,c=x; idx=b.index(x)+1
                if cand==1:
                    if c>hi: side=1
                    elif c<lo: side=-1
                    else: continue
                    ent=c; stop=(hi+lo)/2 if stopmode=="mid" else (lo if side>0 else hi)
                    r=abs(ent-stop)
                    if r<=0: continue
                    trade=(side,ent,stop,ent+side*rr*r,idx,r); break
                else:
                    if h>hi and c<hi: side=-1; stop=h
                    elif l<lo and c>lo: side=1; stop=l
                    else: continue
                    ent=c; r=abs(ent-stop)
                    if r<=0: continue
                    tg=(lo if side>0 else hi) if stopmode=="opp" else ent+side*rr*r
                    if abs(tg-ent)<1.5*r: continue
                    trade=(side,ent,stop,tg,idx,r); break
        else:
            cfg={3:("03:00","04:00","06:00","08:00"),4:("19:00","20:00","23:00","02:00"),5:("08:20","08:30","09:00","09:25")}[cand]
            if cand==5 and iv=="1h": return []
            if cand!=5 and iv=="1h" and False: pass
            o0,o1,sc,end=cfg
            ar=win(o0,o1)
            if cand==5 and iv=="5m": pass
            if not ar: continue
            hi=max(x[2] for x in ar); lo=min(x[3] for x in ar)
            # hourly: opening range = the bar itself; entries on later bars
            for x in win(o1,sc if cand!=3 else sc):
                t,o,h,l,c=x; idx=b.index(x)+1
                if c>hi: side=1
                elif c<lo: side=-1
                else: continue
                ent=c; stop=(hi+lo)/2 if stopmode=="mid" else (lo if side>0 else hi)
                r=abs(ent-stop)
                if r<=0: continue
                trade=(side,ent,stop,ent+side*rr*r,idx,r); break
            end=hm(end)
        if trade is None: continue
        side,ent,stop,tg,idx,r=trade
        ex_t={1:"08:00",2:"08:00",3:"08:00",4:"02:00",5:"09:25",6:"08:00",7:"08:00",8:"08:00"}[cand]; ex_t=hm(ex_t)
        def kk(t): return t-1440 if t>=hm("18:00") else t
        # custom walk using session-order exit
        px=None
        for x in b[idx:]:
            t,o,h,l,c=x
            if kk(t)>=kk(ex_t): px=o; break
            if side>0:
                if l<=stop: px=stop;break
                if h>=tg: px=tg;break
            else:
                if h>=stop: px=stop;break
                if l<=tg: px=tg;break
        if px is None: px=b[-1][4]
        pnl=(px-ent)*side*mult-cost
        out.append((sd,pnl,pnl/(r*mult)))
    return out
def stats(tr):
    if not tr: return dict(n=0,win=0,pf=0,avgR=0,net=0,mdd=0)
    p=np.array([t[1] for t in tr]); R=np.array([t[2] for t in tr])
    gw=p[p>0].sum(); gl=-p[p<0].sum(); cum=np.cumsum(p)
    return dict(n=len(p),win=round(100*(p>0).mean(),1),pf=round(gw/gl,2) if gl else 9.99,avgR=round(R.mean(),3),net=round(p.sum()),mdd=round((np.maximum.accumulate(cum)-cum).max()))
if __name__=="__main__":
    names={1:"1 Asian-range breakout (London)",2:"2 Asian-range fade",3:"3 London 03:00 ORB",4:"4 Tokyo 19:00 ORB",5:"5 COMEX 08:20 ORB",6:"6 Asia fade after London sweep (ATR filter, RR>=1.75)",7:"7 Asia breakout + EMA200 agree",8:"8 Asia breakout, EMA200 disagree (inverse)"}
    combos={6:[("rr",2.0),("rr",3.0)],7:[("mid",1.5),("mid",2),("opp",1.5),("opp",2)],8:[("mid",1.5),("mid",2),("opp",1.5),("opp",2)],1:[("mid",1.5),("mid",2),("opp",1.5),("opp",2)],2:[("opp",1.5),("rr",1.5),("rr",2)],3:[("mid",1.5),("mid",2),("opp",1.5),("opp",2)],4:[("mid",1.5),("mid",2),("opp",1.5),("opp",2)]}
    rows=[];res={}
    for n in("gc","nq"):
        d=load(n,"1h"); prep(n,d); days=sorted(set(sess_day(d.index))); cut=days[int(len(days)*.65)]
        for c in(1,2,3,4,6,7,8):
            if c==4 and n=="nq": pass
            sc=[]
            for sm,rr in combos[c]:
                tr=run(d,n,c,sm,rr,"1h"); ins=[t for t in tr if t[0]<cut]; oos=[t for t in tr if t[0]>=cut]
                sc.append((stats(ins)["net"],sm,rr,ins,oos,tr))
            best=max(sc,key=lambda x:x[0])
            for s_ in sc:
                tag="*PICK*" if s_ is best else ""
                rows.append((n,names[c],f"{s_[1]}/{s_[2]}",tag,stats(s_[3]),stats(s_[4])))
            res[(n,c)]=best
        # daily pnl correlation of picks
    # 5m sanity
    print("hourly cut-date held-out start:",cut)
    f=open("table.md","w")
    f.write("| Sym | Candidate | stop/RR | pick | IS n | IS win% | IS PF | IS avgR | IS net$ | OOS n | OOS win% | OOS PF | OOS avgR | OOS net$ | OOS maxDD$ |\n|"+"---|"*15+"\n")
    for n,nm,p,tag,a,b in rows:
        f.write(f"| {n} | {nm} | {p} | {tag} | {a['n']} | {a['win']} | {a['pf']} | {a['avgR']} | {a['net']} | {b['n']} | {b['win']} | {b['pf']} | {b['avgR']} | {b['net']} | {b['mdd']} |\n")
    f.write("\n5m sanity (last ~70 days, all trades, picked params from hourly; cand5 all variants):\n\n| Sym | Candidate | stop/RR | 5m n | win% | PF | avgR | net$ | maxDD$ | 1h same-window net$ |\n|"+"---|"*10+"\n")
    for n in("gc","nq"):
        d5=load(n,"5m"); d1=load(n,"1h"); st=d5.index[0].tz_localize(None).normalize() if False else d5.index[0]
        for c in(1,2,3,4,5,6,7,8):
            for sm,rr in (combos.get(c) or [("mid",1.5),("mid",2),("opp",1.5),("opp",2)]):
                t5=run(d5,n,c,sm,rr,"5m"); s5=stats(t5)
                if c!=5:
                    t1=[t for t in run(d1,n,c,sm,rr,"1h") if t[0]>=sess_day(d5.index[:1])[0]]; n1=stats(t1)["net"]
                else: n1="n/a"
                f.write(f"| {n} | {names[c]} | {sm}/{rr} | {s5['n']} | {s5['win']} | {s5['pf']} | {s5['avgR']} | {s5['net']} | {s5['mdd']} | {n1} |\n")
    # daily pnl correlation among picks (OOS)
    f.write("\nDaily-P&L correlation between picked candidates (full sample, gc):\n\n")
    ser={}
    for c in(1,2,3,4,6,7,8):
        b=res[("gc",c)]; ser[c]=pd.Series({t[0]:t[1] for t in b[5]})
    f.write(pd.DataFrame(ser).fillna(0).corr().round(2).to_markdown()+"\n")
    f.close(); print(open("table.md").read())
