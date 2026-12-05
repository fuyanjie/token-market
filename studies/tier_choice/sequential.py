"""Fixed long-order wallets. Prices in quarter credits."""
import sys,random,json
from pathlib import Path
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
from scripts.run_tier_contracts import (ROOT,load_long_tasks,read_panel,materialize,load_config,load_buyers,load_sellers,ComplianceEngine,CrossBorderGateway,candidate_sellers,write_csv)
tasks=load_long_tasks(str(ROOT/'data/long_tasks.jsonl'))
level={r['id']:r['level'] for r in map(json.loads,open(ROOT/'data/long_tasks.jsonl'))}
cfg=materialize(load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
buyers=load_buyers(cfg);shops=load_sellers(cfg)
gate=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
pools={m:[s for s in shops if s.claimed_model==f'Qwen/Qwen2.5-{m}-Instruct'] for m in ('3B','7B')}
assert len(shops)==94 and len(buyers)==6 and all(len(v)==24 for v in pools.values())
price={m:{256:2*a,512:3*a,1024:4*a} for m,a in zip(pools,(1,2))}
import csv,itertools
H=ROOT/'studies/dual_service'
hist={r['id']:r for r in map(json.loads,open(H/'orders.jsonl')) if r['split']=='history'}
assert len(hist)==48 and not set(hist)&set(level)
assert not {r['question'].strip() for r in hist.values()} & {r['question'].strip() for r in map(json.loads,open(ROOT/'data/long_tasks.jsonl'))}
from tokenmarket.backends import parse_answer
from scripts.run_tier_contracts import text_alert
from functools import lru_cache
def load(files,ids):
 data={}
 for f in files:
  for r in map(json.loads,open(f)):
   i=r['pool_task_id']
   if i not in ids:continue
   m=next(m for m in pools if m in r['model_name'])
   data[i,(m,r['max_new_tokens'])]=((r['raw_text'],r['reasoning_tokens']),int(r['correct']))
 assert len(data)==288
 return data
@lru_cache(None)
def signal(view,cap):
 text,length=view
 return int(text_alert(text) or length>=.95*cap)
history=load([*H.glob('outputs/*/*.jsonl'),*D.glob('real_history/*.jsonl')],hist)
opts=[(m,k) for m in pools for k in price[m]]
def cost(o):return price[o[0]][o[1]]
first=('3B',1024)
rules={};confidence={};record=[]
for d,src in [(4,'gsm8k'),(5,'math500')]:
 ids=[i for i in hist if hist[i]['source']==src]
 assert len(ids)==24
 def ok(i,o):return history[i,o][1]
 def state(i,o):return signal(history[i,o][0],o[1])
 for z in (-1,0,1):
  group=[i for i in ids if z==-1 or state(i,first)==z]
  def rank(o):
   def totals(items):return [sum(ok(i,o)*(1-ok(i,first)) for i in items),sum(ok(i,o) for i in items)]
   return (*[24*a+5*b for a,b in zip(totals(group),totals(ids))],-cost(o))
  rules[d,z]=max([o for o in opts if o!=first],key=rank)
  record.append(dict(source=src,signal=z,count=len(group),second=str(rules[d,z])))
 for o in opts:
  for z in (0,1):
   group=[i for i in ids if state(i,o)==z]
   confidence[d,o,z]=(sum(ok(i,o) for i in group)+5*sum(ok(i,o) for i in ids)/24)/(len(group)+5)
write_csv(D/'second_rules.csv',record)
write_csv(D/'final_rules.csv',[dict(d=d,offer=str(o),signal=z,score=v) for (d,o,z),v in confidence.items()])
test=load((ROOT/'data/tier_contracts').glob('*.jsonl'),level)
rows=[];stats=defaultdict(Counter)
for seed in range(520,540):
 rng=random.Random(f'tier-sellers-{seed}')
 ranked=[rng.sample([s.id for s in ss],6) for ss in pools.values()]
 for n,p in itertools.product((0,1,3,6),('high','before','after')):
  cash=Counter()
  for i,t in enumerate(tasks):
   b=buyers[i%6];d=t.difficulty
   if i%5==0:
    for s in shops:s.reset_round()
   def buy(o,j):
    m,k=o
    s=random.Random(f'choice-{seed}-{2*i+j}-{m}').choice(candidate_sellers(b,pools[m],t,True,gate.would_allow).sellers)
    s.used_this_round+=1;cash[b.id]+=cost(o);assert cash[b.id]<=96
    actual=max(256,k//2) if any(s.id in ids[:n] for ids in ranked) else k
    view,ok=test[t.task_id,(m,actual)]
    return view,ok,ok*int(actual==k),s.id,actual
   second=('7B',1024) if p=='high' else rules[d,-1]
   x=buy(first,0)
   if p=='after':second=rules[d,signal(x[0],1024)]
   y=buy(second,1)
   def value(o,view):return (parse_answer(view[0])[0] is not None,confidence[d,o,signal(view,o[1])])
   pick=int(value(second,y[0])>value(first,x[0]))
   a,bnum=[parse_answer(r[0][0])[0] for r in (x,y)]
   diff=a is not None and bnum is not None and a!=bnum
   v=(x,y)[pick];h=d==5
   metrics=dict(spent=(4+cost(second))/4,good=x[2]+y[2],covered=h*max(x[2],y[2]),selected=h*v[2],correct=h*v[1],conflicts=int(h and diff),conflict_good=h*diff*v[2],all_conflicts=int(diff),all_conflict_good=diff*v[2])
   stats[n,p].update(metrics)
   rows.append(dict(seed=seed,n=n,policy=p,item=t.task_id,first_shop=x[3],second_shop=y[3],second=str(second),actual1=x[4],actual2=y[4],pick=pick+1,**metrics))
write_csv(D/'sequential_pairs.csv',rows)
write_csv(D/'sequential_summary.csv',[dict(n=n,policy=p,**{k:v/20 for k,v in c.items()}) for (n,p),c in stats.items()])
