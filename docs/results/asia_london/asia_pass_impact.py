import sys,os,numpy as np,pandas as pd,json
sys.path.insert(0,'/home/user/opogabuuga/docs/results/session21/pro_rules')
sys.path.insert(0,'/home/user/opogabuuga/docs/results/asia_london')
os.chdir('/home/user/opogabuuga/docs/results/asia_london')
import sim2
from sim2 import sim_path,load_plans,make_paths,ERAS
import yt_bt
tr=yt_bt.asia_orb('gc','1h',2.0,yt_bt.hm(19,0))
A=pd.DataFrame(tr,columns=['d','pnl','R']); A['d']=pd.to_datetime(A.d)
A['risk']=A.pnl/A.R*-1  # placeholder
# risk per micro = pnl/R gives risk$ incl cost approx
A['risk']=(A.pnl/A.R).abs()
print(len(A),A.pnl.sum(),A.pnl.mean(),(A.pnl>0).mean(),A.risk.describe().to_dict(),A.pnl.min(),A.pnl.max(),sorted(set(A.d.dt.weekday)))
A.to_csv('/tmp/claude-0/s/asia_trades.csv',index=False)
t=pd.read_csv('/home/user/opogabuuga/docs/results/session20/strategy_review/streams_BASE.csv'); t['entry']=0.0
P=load_plans()
def ny_days(era):
    a,b=ERAS[era]; days=pd.bdate_range(a,b)
    g={k:v.sort_values('ek')[['pnl','mae','risk','entry']].values.tolist() for k,v in t.groupby('d')}
    return days,[g.get(d.strftime('%Y-%m-%d'),[]) for d in days]
cut=pd.Timestamp('2026-02-02')
def pool(sub):
    g={d:[x] for d,x in zip(sub.d,zip(sub.pnl,sub.pnl.clip(upper=0).abs()*0+sub.risk,sub.risk,[0.0]*len(sub)))}
    # tuple (pnl,mae,risk,entry); mae=risk if loss else 0.5*risk
    return {d:[(p,(r if p<0 else 0.5*r),r,0.0)] for d,p,r in zip(sub.d,sub.pnl,sub.risk)}
def asia_seq(sub,L,rng,block=10):
    ds=sorted(set(d for d in pd.bdate_range(A.d.min(),A.d.max()) if d.weekday() in (1,2,3,4)))
    pl=pool(sub); out=[]
    while len(out)<L:
        i=int(rng.integers(0,len(ds))); out.extend(pl.get(d,[]) and pl[d] or [] for d in ds[i:i+block])
        # out entries are lists; ok
    return out[:L]
def run(plan,era,mode,N=1000,cap_frac=None,sub=None,seed=11):
    p=P[plan]; row=p['tabs']['regular']; days,ny=ny_days(era); L=len(ny)
    paths=make_paths(L,N,400,10,7); rng=np.random.default_rng(seed)
    c={'pass':0,'bust':0,'stuck':0,'open':0}; ps=[]
    for idx in paths:
        if mode=='ny': dd=ny; ii=idx
        else:
            aseq=asia_seq(sub,len(idx),rng); dd=[]
            for k,di in enumerate(idx):
                a=aseq[k] if days[di].weekday() in (1,2,3,4) else []
                if cap_frac is not None: a=[x for x in a if x[2]<=cap_frac*p['dll']]
                dd.append(a+ny[di])
            ii=range(len(idx))
        o,s=sim_path(dd,ii,p,row,True,shrink=False)
        c[o]+=1
        if o=='pass': ps.append(s)
    return dict(pass_=100*c['pass']/N,bust=100*(c['bust']+c['stuck'])/N,open=100*c['open']/N,days=float(np.median(ps)) if ps else 0)
res={}
for plan in ['lucid_pro_25k','lucid_pro_50k','lucid_pro_100k','lucid_pro_150k']:
    for era in ['all','j']:
        r={'ny':run(plan,era,'ny')}
        r['ny+asia']=run(plan,era,'a',sub=A)
        r['ny+asia_IS']=run(plan,era,'a',sub=A[A.d<cut])
        r['ny+asia_cap25']=run(plan,era,'a',sub=A,cap_frac=0.25)
        res[plan+'|'+era]=r; print(plan,era,json.dumps(r),flush=True)
json.dump(res,open('/tmp/claude-0/s/res.json','w'))
