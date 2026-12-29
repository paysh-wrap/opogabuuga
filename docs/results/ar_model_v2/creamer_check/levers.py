import sys;sys.path.insert(0,'/path/to/scratch')
from of import *
days,sg=pickle.load(open(S+'/of.pkl','rb'))
f=lambda **k:run(days,sg,**k)
V={'LIVE':{}}
for b in (.75,1.,None): V[f'BE {b}']=dict(be=b)
V['no trail']=dict(trail=0);V['trail15']=dict(trail=15);V['BE1 trail15']=dict(be=1.,trail=15)
for r in (1.5,2.5,3.): V[f'RR {r}']=dict(rr=r)
V['first 2h']=dict(t1=120);V['first 1h']=dict(t1=60);V['midday']=dict(t0=120,t1=240);V['late']=dict(t0=240)
for m in (5.,10.,20.): V[f'min stop {m}pt']=dict(mint=m)
for m in (15.,30.): V[f'max stop {m}pt']=dict(maxt=m)
for k in ('ABS','DIV','STK'): V['only '+k]=dict(flt=lambda x,k=k:x['kind']==k)
V['2+ locations']=dict(flt=lambda x:x['loc']>=2);V['key level']=dict(flt=lambda x:x['key'] is not None);V['EXP env']=dict(flt=lambda x:x['env']=='EXP');V['ROT env']=dict(flt=lambda x:x['env']=='ROT');V['with bias']=dict(flt=lambda x:x['bias']==x['d'])
for n,k in V.items(): show(n,f(fixed=True,**k))
import copy
rng=np.random.default_rng(1);res=[]
print('random side, zero cost vs real, zero cost (1 micro)')
inv=[dict(x,d=-x['d'],aLo=days[x['day']][1][min(x['j'],389),0]-abs(days[x['day']][1][min(x['j'],389),0]-(x['aLo'] if x['d']>0 else x['aHi'])),aHi=days[x['day']][1][min(x['j'],389),0]+abs(days[x['day']][1][min(x['j'],389),0]-(x['aLo'] if x['d']>0 else x['aHi']))) for x in sg]
show('real side',f(fixed=True,cost=0.));show('opposite',run(days,inv,fixed=True,cost=0.))
for s in range(40):
    p=rng.random(len(sg))<.5;t=run(days,[a if u else b for a,b,u in zip(sg,inv,p)],fixed=True,cost=0.);res.append(t.pnl.sum())
print('random 40: mean',np.mean(res),'5/95',np.percentile(res,[5,95]))
