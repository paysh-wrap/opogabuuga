import sys,numpy as np,pandas as pd
src=open('docs/results/ar_model_v2/creamer_check/of.py').read().split("if __name__==")[0]
src=src.replace("range(21,ND)","range(6,ND)").replace("min_periods=20","min_periods=5")
g={};exec(src,g)
b=pd.read_csv('docs/results/new_strategies/candace_london_asia/bars_mnq_1m.csv',parse_dates=['et_open_naive'],index_col=0)
days=[]
for d,x in b.groupby(b.index.date):
    if x.index[0].weekday()>4: continue
    r=x.between_time('09:30','15:59')
    if len(r)<370: continue
    r=r.reindex(pd.date_range(f'{d} 09:30',periods=390,freq='min'));r['close']=r.close.ffill().bfill()
    for c in('open','high','low'): r[c]=r[c].fillna(r.close)
    days.append((str(d),r[['open','high','low','close','volume']].fillna(0).values.astype(float)))
sg=g['signals'](days);print('days',len(days),days[0][0],days[-1][0],'signals',len(sg),'loc ok',sum(x['ok'] for x in sg))
for lab,mt in(('60 pt',60.),('70 pt',70.),('no limit',999.)):
    t=g['run'](days,sg,maxt=mt);print(lab,g['st'](t))
t=g['run'](days,sg,maxt=999.,fixed=True);print(t[['d','risk','pnl']].sort_values('risk').round(1).to_string())
