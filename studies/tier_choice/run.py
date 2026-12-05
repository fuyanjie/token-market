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
write_csv(D/'quotes.csv',[dict(shop=s.id,country=s.jurisdiction,model=m,**{str(k):v/4 for k,v in price[m].items()}) for m,ss in pools.items() for s in ss])
rows=[];stats=defaultdict(Counter)
for seed in range(520,540):
 rng=random.Random(f'tier-sellers-{seed}')
 ranked=[rng.sample([s.id for s in ss],6) for ss in pools.values()]
 for policy in ('high','choice','locked'):
  cash=Counter({b.id:96 for b in buyers});saved=Counter();unique=defaultdict(set)
  for i,t in enumerate(tasks):
   b=buyers[i%6];hard=t.difficulty==5
   cap=1024 if hard or policy=='high' else 256 if level[t.task_id]==6 else 512
   for slot in range(2):
    step=i*2+slot
    if step%10==0:
     for s in shops:s.reset_round()
    allowance=4*(slot+1)
    # Keep ordinary model allocation on easier items; release surplus only for hard ones.
    max_high_price=allowance+(saved[b.id] if hard and policy=='choice' else 0)
    for m in ('7B','3B'):
     if price[m][1024]>max_high_price:continue
     offers=candidate_sellers(b,pools[m],t,True,gate.would_allow).sellers
     if offers:break
    else:raise ValueError(step)
    shop=random.Random(f'choice-{seed}-{step}-{m}').choice(offers)
    shop.used_this_round+=1
    paid=price[m][cap];cash[b.id]-=paid;saved[b.id]+=allowance-paid
    assert cash[b.id]>=0 and saved[b.id]>=0
    for n in (0,1,3,6):
     down=any(shop.id in ids[:n] for ids in ranked)
     actual=max(256,cap//2) if down else cap
     ok=truth[t.task_id,m,actual];good=ok*int(actual==cap)
     c=stats[n,policy];c.update(dict(filled=1,cost=paid/4,correct=ok,good=good,breach=int(actual!=cap),hard_correct=ok*hard,hard_good=good*hard,hard_cost=paid/4*hard,hard7=int(hard and m=='7B')))
     for label,v in [('count',1),('paid',paid/4),('good',good)]:c[f'{label}_{cap}']+=v
     if hard and ok:unique[n].add(t.task_id)
     rows.append(dict(seed=seed,n=n,policy=policy,step=step,buyer=b.id,item=t.task_id,hard=int(hard),shop=shop.id,model=m,ordered=cap,actual=actual,paid=paid/4,balance=cash[b.id]/4,correct=ok,good=good))
  for n in (0,1,3,6):stats[n,policy]['hard_unique']+=len(unique[n])
fields=sorted(set().union(*stats.values()))
write_csv(D/'orders.csv',rows)
write_csv(D/'summary.csv',[dict(n=n,policy=p,**{j:c[j]/20 for j in fields}) for (n,p),c in sorted(stats.items())])
