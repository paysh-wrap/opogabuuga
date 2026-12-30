# Parametric estimate only: session P&L ~ normal, mean from the replay; spread fitted to the published Fast odds.
import numpy as np
T,L=6000.,3000.; N=20000
def run(mean,sd,seed=1,days=400):
    z=np.random.default_rng(seed).standard_normal((N,days))
    eq=np.zeros(N);pk=np.zeros(N);st=np.zeros(N,int)
    for d in range(days):
        a=st==0
        room=np.minimum(pk,L+100)-L; cush=eq-room       # EOD trail, locks at +100
        k=np.clip(np.floor((L-cush)/1100),0,2); f=1-k/3  # D253 loss steps
        f=np.where(cush<500,0,f)
        eq=np.where(a,eq+f*(mean+sd*z[:,d]),eq); pk=np.maximum(pk,eq)
        room=np.minimum(pk,L+100)-L
        dead=(eq<=room)|(eq-room<500)
        st=np.where(a&(eq>=T),d+1,np.where(a&dead,-(d+1),st))
    return st
def odds(st,days): return ((st>0)&(st<=days)).mean()
fm=4532/39
best=min(range(150,900,25),key=lambda s:abs(odds(run(fm,s,days=70),70)-.76))
print("fitted Fast sd",best,"check half edge",odds(run(fm/2,best,days=70),70),"published .31")
r=best/fm
for name,m in (("Normal 175/225",2189/39),("203/225 std only",None),("203/261 both",2189/39*203/175),("Fast 350/450",fm)):
    ms=[m] if m else [2189/39*x for x in (1.10,1.16)]
    for mm in ms:
        for lab,e in (("full",1),("half",.5),("none",0)):
            s=run(mm*e,mm*r); w=s[s>0]
            print(f"{name:18} {mm:6.1f}/day {lab}: 65d {odds(s,65):.0%} 70d {odds(s,70):.0%} ever(400d) {(s>0).mean():.0%} fail {(s<0).mean():.0%} median {np.median(w) if len(w) else 0:.0f}")
def n(cap,p): return min(5,int(cap//(2*p+1.5)))
for c in (175,203,225): print(c,[(p,n(c,p)) for p in (15,20,25,30,35,41,45,50,55,60,69)])
