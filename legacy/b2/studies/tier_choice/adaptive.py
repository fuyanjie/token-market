"""Fixed long-order wallets. Prices in quarter credits."""
import sys,random,json
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
from scripts.run_tier_contracts import (ROOT,load_long_tasks,read_panel,materialize,load_config,load_buyers,load_sellers,ComplianceEngine,CrossBorderGateway,candidate_sellers,write_csv)
tasks=load_long_tasks(str(ROOT/'data/long_tasks.jsonl'))
level={r['id']:r['level'] for r in map(json.loads,open(ROOT/'data/long_tasks.jsonl'))}
truth={(r['task'],r['model'],r['delivered']):int(r['correct']) for r in read_panel(tasks)}
assert len(truth)==288
cfg=materialize(load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
buyers=load_buyers(cfg);shops=load_sellers(cfg)
gate=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
pools={m:[s for s in shops if s.claimed_model==f'Qwen/Qwen2.5-{m}-Instruct'] for m in ('3B','7B')}
assert len(shops)==94 and len(buyers)==6 and all(len(v)==24 for v in pools.values())
price={m:{256:2*a,512:3*a,1024:4*a} for m,a in zip(pools,(1,2))}
import csv
prior={(int(r['difficulty']),r['model']):int(r['success'])/24 for r in csv.DictReader(open(D/'real_rates.csv')) if r['tier']=='1024'}
out=D/'adaptive';out.mkdir(exist_ok=True)
rounds=[];ledger=[];summary=[];quotes=[];stores=[]
for seed in range(520,540):
 rng=random.Random(f'tier-sellers-{seed}')
 ranked=[rng.sample([s.id for s in ss],6) for ss in pools.values()]
 bill={}
 for m,ss in pools.items():
  for s,f in zip(ss,random.Random(f'price-{seed}-{m}').sample(range(88,112),24)):
   bill[s.id]=f*price[m][1024]//4
   quotes.append(dict(seed=seed,shop=s.id,model=m,**{str(k):f*v/400 for k,v in price[m].items()}))
 audits=set(random.Random(f'audit-{seed}').sample(range(96),19))
 for n in (0,1,3,6):
  bad=set(i for group in ranked for i in group[:n])
  for mode,policy in __import__('itertools').product(('fixed','learn'),('quality','reputation')):
   context=dict(seed=seed,n=n,policy=policy,mode=mode)
   history=defaultdict(list)
   paid=Counter();pending=defaultdict(list);counts=defaultdict(Counter);sales=defaultdict(Counter);tot=Counter()
   for j in range(96):
    for sid,d,ok,breach in pending.pop(j,[]):
     c=counts[sid];c[d]+=1;c[-d]+=ok;c['total']+=1;c['bad']+=breach
    if j%10==0:
     for s in shops:s.reset_round()
     turn=j//10
     action={}
     for sid in sorted(bad):
      recent=history[sid][-6:]
      # Two matched trials per action, followed by greedy realized profit per round.
      probe=random.Random(f'probe-{seed}-{sid}').sample([0,0,1,1],4)
      means=[]
      for a in (0,1):
       past=[v for v in recent if v['down']==a]
       means.append(sum(v['cents'] for v in past)/len(past) if past else 0)
      down=1 if mode=='fixed' else probe[turn] if turn<4 else int(means[1]>=means[0])
      v=dict(**context,turn=turn,shop=sid,down=down,orders=0,cents=0,full_mean=means[0],down_mean=means[1])
      rounds.append(v);history[sid].append(v);action[sid]=v
    t=tasks[j//2];b=buyers[j//2%6];m=('3B','7B')[j%2];d=t.difficulty
    offers=[s for s in candidate_sellers(b,pools[m],t,True,gate.would_allow).sellers if bill[s.id]+paid[b.id]<=2400]
    def rank(s):
     c=counts[s.id];q=(5*prior[d,m]+c[-d])/(5+c[d])
     if policy=='price':q=1
     if policy=='reputation':q*=1-c['bad']/(5+c['total'])
     return q/bill[s.id],-bill[s.id]
    assert offers
    s=max(offers,key=rank);sid=s.id;s.used_this_round+=1
    paid[b.id]+=bill[sid];breach=action[sid]["down"] if sid in bad else 0;actual=512 if breach else 1024
    ok=truth[t.task_id,m,actual]
    profit=bill[sid]-15*price[m][actual]
    if sid in bad:
     action[sid]['orders']+=1
     action[sid]['cents']+=profit
    due=None
    if j in audits:
     cross=s.jurisdiction!=b.jurisdiction
     if not cross or random.Random(f'audit-return-{seed}-{j}').random()<.2:
      due=j+(4 if cross else 1);pending[due].append((sid,d,ok,breach))
    c=counts[sid]
    metrics=dict(filled=1,spent=bill[sid]/100,good=ok*(1-breach),breach=breach,bad_profit=profit*int(sid in bad)/100)
    tot.update(metrics);sales[sid].update(orders=1,profit=profit/100)
    ledger.append(dict(**context,step=j,item=t.task_id,buyer=b.id,shop=sid,model=m,checked=int(j in audits),due=due,prior_checks=c['total'],warnings=c['bad'],correct=ok,**metrics))
   summary.append(dict(**context,**tot,per100=100*tot['good']/96))
   for sid in bill:stores.append(dict(**context,shop=sid,down=int(sid in bad),orders=sales[sid]['orders'],profit=sales[sid]['profit']))
for name,rr in [('quotes',quotes),('orders',ledger),('markets',summary),('shops',stores)]:write_csv(out/(name+'.csv'),rr)
write_csv(out/'rounds.csv',rounds)
base={(int(r['seed']),int(r['n']),r['policy']):r for r in csv.DictReader(open(D/'competition/markets.csv'))}
groups=defaultdict(list);state=defaultdict(dict)
def key(r):return r['n'],r['mode'],r['policy']
for r in summary:
 if r['mode']=='fixed':
  b=base[r['seed'],r['n'],r['policy']]
  assert all(abs(float(b[k])-r[k])<1e-8 for k in ('good','spent','breach','bad_profit'))
 groups[key(r)].append(r)
for r in rounds:state[key(r)][r['seed'],r['turn'],r['shop']]=r
result=[]
for k,rr in groups.items():
 cells=list(state[k].values());late=[x for x in cells if x['turn']>=4]
 assert sum(x['orders']*x['down'] for x in cells)==sum(r['breach'] for r in rr)
 result.append(dict(n=k[0],mode=k[1],policy=k[2],willing=round(100*sum(x['down'] for x in late)/len(late),2) if late else '',orders=sum(x['orders'] for x in cells)/20,**{j:round(sum(r[j] for r in rr)/20,4) for j in ('bad_profit','spent','breach','per100')}))
write_csv(out/'summary.csv',result)
parts=[]
for n in (1,3,6):
 for mode in ('fixed','learn'):
  x=state[n,mode,'quality'];y=state[n,mode,'reputation']
  assert x.keys()==y.keys()
  behavior=flow=stops=starts=0
  for i,a in x.items():
   b=y[i];delta=b['down']-a['down']
   stops+=delta<0;starts+=delta>0
   behavior+=delta*(a['orders']+b['orders'])/2
   flow+=(b['orders']-a['orders'])*(a['down']+b['down'])/2
  parts.append(dict(n=n,mode=mode,behavior=behavior/20,flow=flow/20,stops=stops,starts=starts))
write_csv(out/'decomposition.csv',parts)
