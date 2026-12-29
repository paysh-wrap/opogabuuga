import sys;sys.path.insert(0,'/path/to/scratch')
from of import *
days,sg=pickle.load(open(S+'/of.pkl','rb'))
V=np.array([d[1][:390,4].reshape(78,5).sum(1) for d in days])
prof=[]
for d in days:
    p={}
    for r in d[1]: k=int(np.floor((r[1]+r[2]+r[3])/3));p[k]=p.get(k,0)+r[4]
    prof.append(va(p)[:3])
for x in sg:
    b=x['i']-x['day']*78;x['vol']=V[x['day'],b];x['rel']=x['vol']/np.median(V[x['day']-20:x['day'],b])
    a,z=prof[x['day']-2],prof[x['day']-1];x['mig']=1 if z[2]>a[2] and z[0]>a[0] and z[1]>a[1] else -1 if z[2]<a[2] and z[0]<a[0] and z[1]<a[1] else 0
print('median MNQ 5m volume by year',{y:int(np.median([V[i] for i,d in enumerate(days) if d[0][:4]==y])) for y in('2021','2022','2023','2024','2025','2026')})
T_=[('live',{}),('volume >= 20,000 (5m)',dict(flt=lambda x:x['vol']>=20000)),('volume >= usual for the time',dict(flt=lambda x:x['rel']>=1)),('value migrating with trade',dict(flt=lambda x:x['mig']==x['d'])),('value not against trade',dict(flt=lambda x:x['mig']!=-x['d'])),
('target 1R',dict(rr=1.)),('target 1R, stop fixed',dict(rr=1.,be=None)),('absorption+migration',dict(flt=lambda x:x['kind']=='ABS' and x['mig']!=-x['d'])),('volume+migration+outside',dict(flt=lambda x:x['vol']>=20000 and x['mig']!=-x['d'] and x['side']==x['d']))]
for n,k in T_: show(n,run(days,sg,fixed=True,**k))
