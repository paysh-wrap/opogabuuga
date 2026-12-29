import sys;sys.path.insert(0,'/path/to/scratch')
from of import *
days,sg=pickle.load(open(S+'/of.pkl','rb'))
fib=lambda x:x['bias']==x['d'] and x['dep'] is not None and .705<=x['dep']<=.886
out=lambda x:x['side']==x['d'];rev=lambda x:x['kind']!='STK'
V=[('live',{}),('first 90 min',dict(t1=90)),
('fib zone, bias side',dict(flt=fib)),('fib + outside value',dict(flt=lambda x:fib(x) and out(x))),
('fib or outside value',dict(flt=lambda x:fib(x) or out(x))),
('env matches setup',dict(flt=lambda x:(x['env']=='ROT' and rev(x)) or (x['env']=='EXP' and (x['kind']=='STK' or fib(x))))),
('reversals, rotation',dict(flt=lambda x:x['env']=='ROT' and rev(x))),
('all his rules, all day',dict(flt=lambda x:(fib(x) or out(x)) and ((x['env']=='ROT' and rev(x)) or (x['env']=='EXP' and (x['kind']=='STK' or fib(x)))))),
('all his rules, 90 min',dict(t1=90,flt=lambda x:(fib(x) or out(x)) and ((x['env']=='ROT' and rev(x)) or (x['env']=='EXP' and (x['kind']=='STK' or fib(x))))))]
for n,k in V: show(n,run(days,sg,fixed=True,**k))
