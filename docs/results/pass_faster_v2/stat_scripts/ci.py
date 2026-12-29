import numpy as np
rng=np.random.default_rng(11)
J0=547; L=1252; PASS=1
import sys
sys.path.insert(0,"/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
SIM=F.sim(150,True); PASS=SIM.OUT_PASS; print("PASS code",PASS)
def met(out,ses,idx,h=None):
    o=out[idx]; n=ses[idx]; p=(o==PASS)
    return p.mean()*100, (p&(n<=45)).mean()*100, (p&(n<=60)).mean()*100, (np.median(n[p]) if p.any() else np.nan)
def boot(out,ses,lo,hi,B,nb=2000):
    # starts lo..hi-1; moving blocks of length B (circular not used)
    N=hi-lo; res=[]
    nblk=int(np.ceil(N/B))
    for _ in range(nb):
        st=rng.integers(lo,hi-B+1,size=nblk)
        idx=np.concatenate([np.arange(s,s+B) for s in st])[:N]
        res.append(met(out,ses,idx))
    return np.array(res)
for k in (150,100):
    out,ses=np.load(f"/tmp/claude-0/-home-user-opogabuuga/2141f22a-894c-5095-8dca-b9bb8d2d2550/scratchpad/stat/out{k}.npy")
    print("\n== built",k)
    for name,lo,hi in (("ALL starts",0,L),("JUDGE starts",J0,L),("JUDGE, 60d-complete starts (p45/p60 valid)",J0,L-60),("ALL, 60d-complete",0,L-60)):
        pt=met(out,ses,np.arange(lo,hi))
        for B in (60,120,250):
            r=boot(out,ses,lo,hi,B)
            q=lambda j:(round(np.nanpercentile(r[:,j],2.5),1),round(np.nanpercentile(r[:,j],97.5),1))
            print(f"{name:42s} B={B:3d} pass {pt[0]:.1f} {q(0)} P(>=70)={np.mean(r[:,0]>=70):.2f} | p45 {pt[1]:.1f} {q(1)} | p60 {pt[2]:.1f} {q(2)} | med {pt[3]:.0f} {q(3)}")
    # censoring: share of starts still open
    o=out[J0:]; print("JUDGE starts: open/censored share", round(100*np.mean(o==SIM.OUT_OPEN),1), " stuck/bust", round(100*np.mean((o==SIM.OUT_STUCK)|(o==SIM.OUT_BUST)),1))
    # resolved-only pass for starts with >=250 sessions follow-up
    for lo,hi,nm in ((0,L-250,"ALL starts with >=250d follow-up"),(J0,L-250,"JUDGE starts with >=250d follow-up")):
        pt=met(out,ses,np.arange(lo,hi)); r=boot(out,ses,lo,hi,120); print(nm, "pass %.1f"%pt[0], (round(np.percentile(r[:,0],2.5),1),round(np.percentile(r[:,0],97.5),1)), "n",hi-lo, "open share", round(100*np.mean(out[lo:hi]==SIM.OUT_OPEN),1))
