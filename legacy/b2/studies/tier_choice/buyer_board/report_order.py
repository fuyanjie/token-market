import csv,sys,statistics
from collections import Counter
from pathlib import Path
from decimal import Decimal
d=Path(sys.argv[1])/'order_sweep'
def load(name):
    rows=list(csv.DictReader(open(d/name/'orders.csv')))
    a={(r['seed'],r['buyer'],r['item']):r for r in rows}
    assert len(rows)==len(a)==960 and all(int(r['filled']) for r in rows)
    return a
def good(r):return int(r['correct'])*(1-int(r['breach']))
def warning(a,k,shop,early=False):
    return any(r['seed']==k[0] and r['shop']==shop and r['breach']=='1'
               and r['due'] and int(r['due'])<=int(a[k]['step'])
               and (not early or int(r['step'])<28) for r in a.values())
x,y=load('gsm_11'),load('gsm_10')
focus={k:r['shop'] for k,r in y.items() if r['model']=='3B' and good(x[k]) and not good(r)
       and warning(x,k,r['shop'],True) and not warning(y,k,r['shop'])}
summary=[];detail=[];effects=[]
for mode in ('gsm','math','mixed'):
    a,b=load(mode+'_11'),load(mode+'_10')
    assert a.keys()==b.keys()==x.keys() and all(a[k]['step']==b[k]['step'] for k in a)
    delta=Counter()
    for k in a:delta[k[0]]+=good(b[k])-good(a[k])
    mu=sum(delta.values());w=2.093*statistics.stdev(delta.values())*20**.5
    effects.append(dict(mode=mode,total=mu,per100=mu/9.6,low=(mu-w)/9.6,high=(mu+w)/9.6))
    print(mode,'paired total',mu,round(mu-w,1),round(mu+w,1),'focus states',Counter((good(a[k]),good(b[k])) for k in focus))
    for ratio,p in [(1.1,a),(1,b)]:
        vals=list(p.values())
        summary.append(dict(mode=mode,ratio=ratio,seven=sum(r['model']=='7B' for r in vals),
          spent=sum(Decimal(r['units']) for r in vals)/400,breach=sum(int(r['breach']) for r in vals),
          good=sum(map(good,vals)),focus_good=sum(good(p[k]) for k in focus),
          focus_warn_good=sum(good(p[k])*warning(p,k,s) for k,s in focus.items())))
        for k,s in focus.items():
            r=p[k]
            detail.append(dict(mode=mode,ratio=ratio,seed=k[0],buyer=k[1],item=k[2],step=r['step'],
              old_bad=s,warning=int(warning(p,k,s)),shop=r['shop'],model=r['model'],cap=r['cap'],
              breach=r['breach'],correct=r['correct'],good=good(r)))
for name,rows in [('summary',summary),("effects",effects),("focus",detail)]:
    if not rows:continue
    with open(d/(name+'.csv'),'w') as f:
        writer=csv.DictWriter(f,rows[0].keys());writer.writeheader();writer.writerows(rows)

# Compare the purchased services at full cap, holding both order paths fixed.
import json
truth={(r['pool_task_id'],m,str(r['max_new_tokens'])):int(r['correct'])
       for m in ('3B','7B') for r in map(json.loads,open(d.parent/(m+'.jsonl')))}
with open(d/'attribution.csv','w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(['source','ratio','orders','full_cap_correct','good','lost_to_breach'])
    for source in ('gsm8k','math500'):
        for ratio,path in ((1.1,x),(1,y)):
            orders=[r for r in path.values() if r['item'].startswith(source+'_')]
            full=sum(truth[r['item'],r['model'],r['cap']] for r in orders)
            qualified=sum(map(good,orders))
            writer.writerow([source,ratio,len(orders),full,qualified,full-qualified])
