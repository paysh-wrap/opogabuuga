"""Port of the D253 Order Flow rules to 5 years of MNQ RTH 1-minute bars (ESTIMATED delta, no overnight data)."""
import json,numpy as np,pandas as pd,pickle,sys,multiprocessing as mp
from collections import deque
S='/path/to/scratch';T=.25;ROW=1.0
def load():
    sys.argv=['x',S+'/data/days.pkl'];import os;os.environ['NS_CACHE']=S+'/data/days.json'
    sys.path.insert(0,'/home/user/opogabuuga/docs/results/new_strategies')
    import backtest_new as B
    b,_=B.build(B.load_days())
    return [(d,np.array([[float(x.o),float(x.h),float(x.l),float(x.c),float(x.v)] for x in m])) for d,_g,m in b]
def va(prof):
    ks=sorted(prof);v=[prof[k] for k in ks];tot=sum(v);pi=int(np.argmax(v));lo=hi=pi;acc=v[pi]
    while acc<tot*.7 and(lo>0 or hi<len(ks)-1):
        b=v[lo-1] if lo>0 else -1;a=v[hi+1] if hi<len(ks)-1 else -1
        if a>=b: hi+=1;acc+=a
        else: lo-=1;acc+=b
    return ks[hi]+ROW,ks[lo],ks[pi]+ROW/2,ks,v
def pivots(H,L):
    "last confirmed 2-2 pivots usable AFTER each closed bar: lists of (idx,price)"
    ph,pl=[],[]
    for i in range(2,len(H)-2):
        if H[i]>max(H[i-2],H[i-1]) and H[i]>=max(H[i+1],H[i+2]): ph.append((i,H[i]))
        if L[i]<min(L[i-2],L[i-1]) and L[i]<=min(L[i+1],L[i+2]): pl.append((i,L[i]))
    return ph,pl
def agg(m,n):
    k=len(m)//n;m=m[:k*n].reshape(k,n,5);return np.c_[m[:,0,0],m[:,:,1].max(1),m[:,:,2].min(1),m[:,-1,3],m[:,:,4].sum(1)]
def signals(days):
    ND=len(days);M=np.concatenate([d[1] for d in days]);F=agg(M,5);Q=agg(M,15);N=len(F)
    o,h,l,c,v=F.T;pc=np.r_[o[0],c[:-1]]
    sgn=np.sign(M[:,3]-M[:,0]);u1=np.where(sgn>0,M[:,4],np.where(sgn<0,0,M[:,4]/2));d1=2*u1-M[:,4];delta=d1.reshape(-1,5).sum(1)
    up3=np.zeros(N,int);dn3=np.zeros(N,int);sg=sgn.reshape(-1,5)
    for i in range(N):
        a=b=0
        for x in sg[i]:
            a=a+1 if x>0 else 0;b=b+1 if x<0 else 0;up3[i]=max(up3[i],a);dn3[i]=max(dn3[i],b)
    tr=np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)));sma=lambda x,n:pd.Series(x).rolling(n).mean().values
    atr5=sma(tr,12);er=abs(c-np.r_[[np.nan]*12,c[:-12]])/np.maximum(pd.Series(abs(c-pc)).rolling(12).sum().values,T)
    ov=sma(np.r_[0,np.maximum(np.minimum(h[1:],h[:-1])-np.maximum(l[1:],l[:-1]),0)]/np.maximum(h-l,T),12)
    DH=np.array([d[1][:,1].max() for d in days]);DL=np.array([d[1][:,2].min() for d in days]);DC=np.array([d[1][-1,3] for d in days]);dp=np.r_[DC[0],DC[:-1]]
    datr=pd.Series(np.maximum(DH-DL,np.maximum(abs(DH-dp),abs(DL-dp)))).ewm(alpha=1/20,min_periods=20).mean().shift(1).values
    aD=sma(abs(delta),20);aV=sma(v,20);ph,pl=pivots(Q[:,1],Q[:,2]);H4=agg(M,60) if False else None
    dt=pd.to_datetime([d[0] for d in days]);wk=dt.isocalendar().year.values*100+dt.isocalendar().week.values
    WK={w:(DH[wk==w].max(),DL[wk==w].min()) for w in set(wk)};wl=sorted(WK)
    # 1h-ish trend from 60m blocks of the session
    sig=[];ip=il=-1
    for di in range(21,ND):
        prof={}
        for i in range((di-1)*78,di*78):
            r0,r1=int(np.floor(l[i])),int(np.floor(h[i]))
            for r in range(r0,r1+1): prof[r]=prof.get(r,0)+v[i]/(r1-r0+1)
        pVah,pVal,pPoc,ks,vv=va(prof);pk=max(vv);lv=[];fall=False
        for i in range(1,len(ks)):
            if vv[i]>vv[i-1]:
                if fall and vv[i-1]<=.3*pk and len(lv)<40: lv.append(ks[i-1]+.5)
                fall=False
            elif vv[i]<vv[i-1]: fall=True
        w=wl.index(wk[di]);wH,wL=WK[wl[w-1]] if w else (np.nan,np.nan)
        lev=[('VAH',pVah),('VAL',pVal),('POC',pPoc),('PH',DH[di-1]),('PL',DL[di-1]),('WH',wH),('WL',wL)]+[('LVN',x) for x in lv]
        out=[];C=None;dead=0;s0=di*78;pv=vs=0.
        for b in range(78):
            i=s0+b;pv+=(h[i]+l[i]+c[i])/3*v[i];vs+=v[i];vw=pv/vs
            # ---- 1-minute entries inside this 5m bar (values known up to the finished minute)
            if C is not None and i-C['i']<=2:
                q=C['d'];lo=1e9;hi=-1e9
                for k in range(5):
                    m=M[i*5+k];lo=min(lo,m[2]);hi=max(hi,m[1])
                    if (q>0 and lo<=C['aLo']-T) or (q<0 and hi>=C['aHi']+T): C=None;break
                    back=(m[2]<=C['mid'] and m[3]>m[0] and m[3]>C['lo']) if q>0 else (m[1]>=C['mid'] and m[3]<m[0] and m[3]<C['hi'])
                    pos=.5 if m[1]==m[2] else (m[3]-m[2])/(m[1]-m[2]);pos=pos if q>0 else 1-pos
                    if back:
                        x=dict(C);C=None;j=b*5+k+1
                        if pos>=.5 and x['ok'] and j<390 and not(x['bias']==q and x['dep'] is not None and x['ext']>.886) and dead!=q:
                            x.update(day=di,j=j);sig.append(x)
                        break
            n15=(i+1)//3   # closed 15m bars
            # ---- 5m close
            while ip+1<len(ph) and ph[ip+1][0]+2<n15: ip+=1
            while il+1<len(pl) and pl[il+1][0]+2<n15: il+=1
            bias=0;dep=lambda p:None;ext=0.;vsd=None
            if ip>=0 and il>=0:
                sh,sl=ph[ip],pl[il];R=sh[1]-sl[1]
                if .2*datr[di]<=R<=2.5*datr[di]:
                    bias=1 if sl[0]<sh[0] else -1;a=max((sh if bias>0 else sl)[0]*3,i-400);e=c[a:i+1].min() if bias>0 else c[a:i+1].max()
                    ext=(sh[1]-e)/R if bias>0 else (e-sl[1])/R
                    dep=(lambda p:(sh[1]-p)/R) if bias>0 else (lambda p:(p-sl[1])/R)
                    if ext>.886: dead=bias
                    elif bias==dead: dead=0
            if C is not None and (i-C['i']>=2 or (c[i]<C['lo'] if C['d']>0 else c[i]>C['hi'])): C=None
            lh=h[max(0,i-12):i].max();ll=l[max(0,i-12):i].min();lh2=h[max(0,i-13):i-1].max();ll2=l[max(0,i-13):i-1].min()
            aL,aH=l[i]<=ll,h[i]>=lh;aL1,aH1=l[i-1]<=ll2,h[i-1]>=lh2;hv=abs(delta[i])>=1.5*aD[i] or v[i]>=1.5*aV[i];hl2=(h[i]+l[i])/2
            kd=None
            if aL and hv and delta[i]<0 and c[i]>=hl2: kd=('ABS',1)
            elif aH and hv and delta[i]>0 and c[i]<=hl2: kd=('ABS',-1)
            elif (aL or aL1) and -delta[i-1]>=1.5*aD[i-1] and delta[i]>0 and c[i]>o[i]: kd=('DIV',1)
            elif (aH or aH1) and delta[i-1]>=1.5*aD[i-1] and delta[i]<0 and c[i]<o[i]: kd=('DIV',-1)
            elif aL and up3[i]>=3 and c[i]>o[i]: kd=('STK',1)
            elif aH and dn3[i]>=3 and c[i]<o[i]: kd=('STK',-1)
            if kd:
                q=kd[1];dv=kd[0]=='DIV'
                aLo=(min(l[i],l[i-1]) if dv else l[i]) if q>0 else max(o[i],c[i]);aHi=min(o[i],c[i]) if q>0 else (max(h[i],h[i-1]) if dv else h[i])
                ar=atr5[i-1]/datr[di];env='COMP' if (ar<.0331 and ov[i-1]>.628) or ar>.1216 else 'EXP' if er[i-1]>=.4 else 'ROT'
                D=aLo if q>0 else aHi;f=dep(D) if bias==q else None
                key=next((n for n,p in lev+out+[('VWAP',vw)] if l[i]-3<=p<=h[i]+3),None);side=0
                if ip>=0 and il>=0:
                    a=max(min(ph[ip][0],pl[il][0])*3,i-400);pr={}
                    for z in range(a,i+1): g=np.floor((h[z]+l[z]+c[z])/3);pr[g]=pr.get(g,0)+v[z]
                    vh,vl,*_=va(pr);side=1 if D<vl else -1 if D>vh else 0
                loc=(f is not None and .705<=f<=.886)+(side==q)+(key is not None)
                C=dict(i=i,d=q,kind=kd[0],lo=l[i],hi=h[i],aLo=aLo,aHi=aHi,mid=hl2,ok=env!='COMP' and loc>0 and not(f is not None and f>1.2),env=env,loc=loc,key=key,bias=bias,dep=f,ext=ext,side=side)
            if abs(delta[i])>=3*aD[i] and len(out)<20: out.append(('OUT',(h[i]+l[i]+c[i])/3))
    return sig
def run(days,sig,be=.5,trail=5,rr=2.,maxt=60.,mint=2.,t0=0,t1=360,cap=175.,mx=5,flt=None,fixed=False,cost=2.):
    out=[];cur=-1
    for x in sig:
        if x['day']!=cur: cur=x['day'];n=0;los=0;free=-1
        j=x['j'];q=x['d']
        if j<=free or n>=4 or los>=2 or not t0<=j<t1 or (flt and not flt(x)): continue
        m=days[cur][1];e=m[j,0];st=(x['aLo'] if q>0 else x['aHi'])-q*T;risk=(e-st)*q
        if not mint<=risk<=maxt: continue
        qty=1 if fixed else min(mx,int(cap//(risk*2+1.5)))
        if qty<1: continue
        tp=e+q*rr*risk;s=st;best=e;px=None
        for k in range(j,390):
            a=m[k]
            if (a[2]<=s if q>0 else a[1]>=s): px=(min(s,a[0]) if q>0 else max(s,a[0])) if k>j else s;break
            if (a[1]>=tp+T if q>0 else a[2]<=tp-T): px=tp;break
            best=max(best,a[1]) if q>0 else min(best,a[2])
            if be is not None and (best-e)*q>=be*risk:
                s=max(s,e+T*2) if q>0 and a[3]>e+T*2 else min(s,e-T*2) if q<0 and a[3]<e-T*2 else s
                if trail and (k+1)%trail==0:
                    w=m[k+1-trail:k+1];z=w[:,2].min()-T if q>0 else w[:,1].max()+T
                    if (a[3]-z)*q>0: s=max(s,z) if q>0 else min(s,z)
        if px is None: k=389;px=m[389,3]
        g=(px-e)*q*2-cost;free=k;n+=1;los=los+1 if g<0 else 0
        out.append((days[cur][0],j,q,x['kind'],risk,qty,g*qty,g/(risk*2+cost)))
    return pd.DataFrame(out,columns='d j q kind risk qty pnl R'.split())
def st(t):
    if not len(t): return 'n0'
    p=t.pnl;D=p.groupby(t.d).sum().cumsum();L=-p[p<0].sum();return f"n{len(t):4d} win{(p>0).mean()*100:3.0f} PF{p[p>0].sum()/max(L,1):5.2f} net{p.sum():7.0f} DD{(D.cummax().clip(lower=0)-D).max():6.0f} R{t.R.mean():6.3f}±{t.R.std()/len(t)**.5:.3f}"
def show(n,t): print(f"{n:26s}| PICK {st(t[t.d<'2024'])} | JUDGE {st(t[t.d>='2024'])}",flush=True)
if __name__=='__main__':
    days=load();sg=signals(days);pickle.dump((days,sg),open(S+'/of.pkl','wb'));print('signals',len(sg),'ok days',len(days))
    show('LIVE rules',run(days,sg));show('LIVE 1 micro',run(days,sg,fixed=True));show('zero cost',run(days,sg,cost=0.))
    rng=np.random.default_rng(3)
    a=run(days,sg);print(a.groupby(a.d.str[:4]).pnl.agg(['size','sum']).round().T.to_string())
