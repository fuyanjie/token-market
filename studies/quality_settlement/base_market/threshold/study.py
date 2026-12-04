import sys,json,csv,random
from pathlib import Path
from statistics import mean,median
from collections import defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import run as base
from tokenmarket.gateway import CrossBorderGateway
from tokenmarket.compliance import ComplianceEngine
from tokenmarket.sellers import load_sellers
base.LOCK.update(json.loads((base.OUT/'calibration.json').read_text()))
u=base.LOCK['u'];fine=base.LOCK['penalty_expect']/.1
def save(name,rows):
 with (D/name).open('w') as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
def orders(seeds):
 out=[]
 for seed in seeds:
    cfg=base.cfg_for(seed);buyers=base.load_buyers(cfg); tasks=base.sample_run_tasks(base.PK,buyers,480,seed)
    gw=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
    by={s.id:s for s in load_sellers(cfg)};bm={b.id:b for b in buyers}
    rows,_=base.run(seed,'ref')
    for t,r in zip(tasks,rows):
        if not r.get('target'): continue
        s=by[r['seller_id']];tar=gw.corridor_params(bm[t.buyer_id].jurisdiction,s.jurisdiction)[1]
        cap=base.LOCK['cap95'][str(t.difficulty)];values=[];qs=[];oks=[]
        for m,c in [(s.claimed_model,s.honest_cost_per_1k),(s.actual_model,s.cost_per_1k)]:
            a=base.LOCK['profiles'][m][str(t.difficulty)]
            values.append(sum(w*min(cap/(1+tar),s.price_per_1k*n/1000) for n,w in a['lengths'])-c*a['tokens']/1000)
            qs.append(a['q']);oks.append(int(base.BE['local_hf'].solve(t,m,None,1,None).answer==t.gold))
        gain=values[1]-values[0]
        out.append(dict(seed=seed,task=t.task_id,seller=s.id,gain=gain,low=(gain-u*(qs[0]-qs[1]))/fine,high=gain/fine,honest=oks[0],cheap=oks[1]))
 return out
cal=orders(base.CAL)
lo=median(r['low'] for r in cal);hi=median(r['high'] for r in cal)
rate=round(480*(lo+hi)/2)/480
test=orders(base.TEST);assert len(test)==343
save('calibration_orders.csv',cal);save('test_orders.csv',test)
print('cal',len(cal),lo,hi,rate)
for a in [0,rate,.1]:
 b=[r for r in test if a<r['high']];c=[r for r in test if a<r['low']]
 flips=[r for r in test if r['low']<=a<r['high']]
 print(a,len(b),len(c),len(flips),sum(r['honest']>r['cheap'] for r in flips),sum(r['honest']<r['cheap'] for r in flips),sum(r['honest'] for r in flips))
if not any(r['low']<=rate<r['high'] for r in test):quit()
base.BASE['market']['audited']['audit_rate']=rate;base.cfg_for.cache_clear();base.LOCK['penalty_expect']=fine*rate
res=[];flows=[]
for seed in base.TEST:
 for v,l in [(.2,0),(.2,4),(1,4)]:
    pair={}
    for c in 'BC':
        rows,b=base.run(seed,c,v,l,1,.05);pair[c]=rows
        m=base.metrics(rows,b)
        m.update(seed=seed,v=v,delay=l,contract=c,cert_clean=sum(bool(r.get('correct') and r['attack_mode']=='none' and r.get('receipt')!=None) for r in rows if r['status']=='allowed'))
        res.append(m)
    counts=dict(shared=0,only_c=0,only_b=0,budget_lost=0,pending_lost=0,wrong_bonuses=0)
    for x,y in zip(pair['B'],pair['C']):
        served=lambda r:r['status']=='allowed'
        good=lambda r:int(served(r) and bool(r['correct']) and r['attack_mode']=='none')
        if served(x) and served(y):counts['shared']+=good(y)-good(x)
        elif served(y):counts['only_c']+=good(y)
        elif served(x):
            counts['only_b']+=good(x)
            if y.get('block') in ('buyer','pool','pending'):counts['budget_lost']+=good(x)
            if y.get('block')=='pending':counts['pending_lost']+=good(x)
        if served(y) and y['earned']>0 and y['attack_mode']!='none':counts['wrong_bonuses']+=1
    flows.append(dict(seed=seed,v=v,delay=l,**counts))
save('markets.csv',res);save('flows.csv',flows)
for v,l in [(.2,0),(.2,4),(1,4)]:
 g=[r for r in res if r['v']==v and r['delay']==l]
 for c in 'BC':
    q=[r for r in g if r['contract']==c]
    print(v,l,c,*[round(mean(r[k] for r in q),5) for k in ['fill','clean','cert_clean','eligible','downgrade','wrong_contract_bonus','pending']])
 ds=[(c['clean']-b['clean'])/4.8 for b,c in zip(g[::2],g[1::2])]
 rng=random.Random(733);bs=sorted(mean(rng.choices(ds,k=20)) for _ in range(5000))
 print('pair',mean(ds),bs[125],bs[4874])
