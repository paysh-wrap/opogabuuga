"""W4 (partial): weekday / grade / gap-flag skips on the committed streams. Pick 2019/2021-2023, judge 2024-26.
Streams: CANDACE (pass_faster_c125/streams_candace_base.csv, MNQ, 1 micro pts) and main S19 daily NOISE+FADE pnl.
Selection: for each variant, skip-subset chosen on PICK only if it raises PICK mean/trade; judged on JUDGE. Permutation test on
the best-of-K selection (shuffle labels in PICK, take max uplift) gives the multiple-comparison correction."""
import pandas as pd, numpy as np
R="/home/user/opogabuuga/"
rng=np.random.default_rng(1)
def st(x):
    x=np.asarray(x,float); 
    if len(x)==0: return dict(n=0)
    w=x[x>0].sum(); l=-x[x<0].sum()
    eq=np.cumsum(x); dd=(np.maximum.accumulate(np.r_[0,eq])[1:]-eq).max()
    return dict(n=len(x),win=round((x>0).mean()*100,1),sum=round(x.sum(),1),mean=round(x.mean(),2),pf=round(w/l,2) if l else None,maxdd=round(dd,1))
def study(name,df,val,keys,pick_end,judge_start):
    df=df.sort_values("day").reset_index(drop=True)
    P=df[df.day<=pick_end]; J=df[df.day>=judge_start]
    print(f"\n== {name}  PICK n={len(P)} {st(P[val])}\n   JUDGE n={len(J)} {st(J[val])}")
    out=[]
    for k in keys:
        for v in sorted(df[k].unique()):
            keep=lambda d:d[d[k]!=v]
            p=keep(P);j=keep(J)
            up_p=p[val].sum()-P[val].sum(); up_j=j[val].sum()-J[val].sum()
            out.append((k,v,len(P)-len(p),len(J)-len(j),round(up_p,1),round(up_j,1)))
    print("  skip-variant: (key,value,n_skipped_pick,n_skipped_judge,sum change PICK,sum change JUDGE) [positive = skipping helps]")
    for o in sorted(out,key=lambda o:-o[4]): print("  ",o)
    # selection-corrected: best PICK uplift under label permutation
    best=max(o[4] for o in out); cnt=0; B=2000
    for _ in range(B):
        m=0
        for k in keys:
            lab=rng.permutation(P[k].values)
            for v in np.unique(lab): m=max(m,-P[val].values[lab==v].sum())
        cnt+= m>=best
    print(f"  best PICK uplift {best}; permutation p (best-of-{len(out)}) = {cnt/B:.3f}")
c=pd.read_csv(R+"docs/results/pass_faster_c125/streams_candace_base.csv")
c["dow"]=pd.to_datetime(c.day).dt.dayofweek
c["gap"]=c.conf.str.contains("GAP"); c["hour"]=c.time.str[:2]
c["ret"]=c.pts-2.0/2.0*0   # pts gross of cost; net cost ~1 pt/micro RT not removed (same for all variants)
study("CANDACE MNQ pts (2021-10..2026-10)",c,"pts",["dow","grade","gap","hour"],"2023-12-31","2024-01-01")
s=pd.read_csv(R+"backend/app/backtest/data/main_strategy_s19.csv",comment="#").rename(columns={"d":"day"})
s["dow"]=pd.to_datetime(s.day).dt.dayofweek; s["hour"]=s.entry_time.str[:2]
print("\nS19 by strategy:",s.groupby("strategy").pnl.agg(["count","sum"]).to_dict())
study("S19 main daily NOISE+FADE $ (2019-05..2026-11, Mondays already off)",s,"pnl",["dow","strategy","hour"],"2023-12-31","2024-01-01")
