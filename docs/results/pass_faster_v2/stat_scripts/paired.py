import sys, numpy as np
sys.path.insert(0,"/home/user/opogabuuga/docs/results/pass_faster_v2")
import final_local as F
rng=np.random.default_rng(5)
def arr(k,**p):
    S=F.sim(k,True); e=S.evaluate(S.mk(**F.cfg(k,**p))); r=e["_roll"]; return r["out"],r["ses"],S.OUT_PASS,S.J0
PR={25:dict(F.BUILT[25],stop=100),50:dict(F.BUILT[50],stop=100,lock=100)}
for k,var in ((25,dict(dlock=0.3)),(50,dict(dlock=0.3))):
    b=PR[k]; o0,s0,P,J0=arr(k,**b); o1,s1,_,_=arr(k,**dict(b,**var)); L=len(o0)
    def m(o,s,idx): p=(o[idx]==P); n=s[idx]; return np.array([p.mean(),(p&(n<=45)).mean(),(p&(n<=60)).mean()])*100
    for nm,lo,hi in (("ALL",0,L-60),("JUDGE",J0,L-60)):
        N=hi-lo;B=120;nb=int(np.ceil(N/B));d=[]
        for _ in range(3000):
            st=rng.integers(lo,hi-B+1,size=nb); idx=np.concatenate([np.arange(x,x+B) for x in st])[:N]
            d.append(m(o1,s1,idx)-m(o0,s0,idx))
        d=np.array(d); pt=m(o1,s1,np.arange(lo,hi))-m(o0,s0,np.arange(lo,hi))
        print(k,"dlock0.3 vs base",nm,"diff pass/p45/p60",pt.round(2),"95%CI p60",np.percentile(d[:,2],[2.5,97.5]).round(2),"pass",np.percentile(d[:,0],[2.5,97.5]).round(2),"base p60 %.1f"%m(o0,s0,np.arange(lo,hi))[2])
