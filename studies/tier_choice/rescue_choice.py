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
wins=defaultdict(set)
score=Counter()
for m in pools:
 for cap in price[m]:
  seen=set()
  files=(H/'outputs'/m.lower()).glob('*.jsonl') if cap==1024 else (D/'real_history').glob(f'{m}_{cap}_*.jsonl')
  for file in files:
   for r in map(json.loads,open(file)):
    i=r['pool_task_id']
    if i not in hist:continue
    assert i not in seen and r['gold']==hist[i]['gold'] and r['max_new_tokens']==cap
    assert m in r['model_name'] and r['dtype']=='bfloat16' and r['batch_size']==16
    seen.add(i)
    d=r['difficulty']
    assert d==(4 if hist[i]['source']=='gsm8k' else 5)
    score[d,m,cap]+=int(r['correct'])
    if r['correct']:wins[d,(m,cap)].add(i)
  assert seen==set(hist)
assert sorted(Counter(r['source'] for r in hist.values()).values())==[24,24]
write_csv(D/'real_rates.csv',[dict(difficulty=d,model=m,tier=k,success=v,total=24) for (d,m,k),v in score.items()])
# Optimize expected good count over each buyer's known queue, then minimize spend.
options=[(m,k) for m in pools for k in price[m]]
anchors={d:max(options,key=lambda o:(len(wins[d,o]),-price[o[0]][o[1]])) for d in (4,5)}
write_csv(D/'rescue_rates.csv',[dict(difficulty=d,first=str(a),second=str(o),misses=24-len(wins[d,a]),rescued=len(wins[d,o]-wins[d,a]),second_correct=len(wins[d,o])) for d,a in anchors.items() for o in options])
def plan(policy):
 result={}
 for j in range(6):
  dp={0:((0,0),())}
  for i in range(j,48,6):
   nxt={}
   for spent,(v,path) in dp.items():
    for pair in itertools.combinations_with_replacement(options,2):
     if policy=='different' and pair[0][0]==pair[1][0]:continue
     total=spent+sum(price[m][k] for m,k in pair)
     if total>96:continue
     d=tasks[i].difficulty
     rescued=0
     if policy=='rescue':
      first=anchors[d]
      if first not in pair or pair[0]==pair[1]:continue
      second=pair[1] if pair[0]==first else pair[0]
      rescued=len(wins[d,second]-wins[d,first])
     val=(v[0]+rescued,v[1]+sum(score[d,m,k] for m,k in pair))
     if total not in nxt or val>nxt[total][0]:nxt[total]=(val,path+((i,pair),))
   dp=nxt
  best=max(dp,key=lambda z:(dp[z][0],-z))
  result.update(dict(dp[best][1]))
 return result
plans={p:plan(p) for p in ('rescue','different')}
truth={(r['task'],r['model'],r['delivered']):int(r['correct']) for r in read_panel(tasks)}
assert len(truth)==288
target={i for (i,m,k),ok in truth.items() if ok and i.startswith('math') and not any(truth[i,j,1024] for j in pools)}
assert len(target)==3
rows=[]
for seed in range(520,540):
 rng=random.Random(f'tier-sellers-{seed}')
 ranked=[rng.sample([s.id for s in ss],6) for ss in pools.values()]
 for policy,orders in plans.items():
  cash={b.id:96 for b in buyers}
  for i,t in enumerate(tasks):
   b=buyers[i%6]
   for slot,(m,cap) in enumerate(orders[i]):
    step=i*2+slot
    if step%10==0:
     for s in shops:s.reset_round()
    offers=candidate_sellers(b,pools[m],t,True,gate.would_allow).sellers
    shop=random.Random(f'choice-{seed}-{step}-{m}').choice(offers)
    shop.used_this_round+=1
    paid=price[m][cap];cash[b.id]-=paid
    assert cash[b.id]>=0
    for n in (0,1,3,6):
     actual=max(256,cap//2) if any(shop.id in ids[:n] for ids in ranked) else cap
     ok=truth[t.task_id,m,actual]
     rows.append(dict(seed=seed,n=n,policy=policy,step=step,buyer=b.id,item=t.task_id,hard=int(t.difficulty==5),shop=shop.id,model=m,anchor=int(policy=='rescue' and (m,cap)==anchors[t.difficulty]),ordered=cap,actual=actual,paid=paid/4,balance=cash[b.id]/4,correct=ok,good=ok*int(actual==cap)))
write_csv(D/'rescue_orders.csv',rows)
groups=defaultdict(list)
for f in ['orders.csv','rescue_orders.csv']:
 for r in csv.DictReader(open(D/f)):
  if r['policy'] in ('high','different','rescue'):groups[int(r['n']),r['policy']].append(r)
summary=[]
for (n,p),rr in sorted(groups.items()):
 assert len(rr)==1920 and [(r['seed'],r['step'],r['item'],r['buyer']) for r in rr]==[(r['seed'],r['step'],r['item'],r['buyer']) for r in groups[n,'high']]
 def unique(field):return {(r['seed'],r['item']) for r in rr if r['hard']==r[field]=='1'}
 summary.append(dict(n=n,policy=p,cost=sum(float(r['paid']) for r in rr)/20,good=sum(int(r['good']) for r in rr)/20,hard_unique=len(unique('correct'))/20,hard_good_unique=len(unique('good'))/20,target_correct=sum(i in target for _,i in unique('correct'))/20,target_good=sum(i in target for _,i in unique('good'))/20))
write_csv(D/'rescue_summary.csv',summary)
for p,orders in plans.items():print(p,Counter((tasks[i].difficulty,*o) for i,pair in orders.items() for o in pair))
for i in sorted(target):print(i,[(m,k) for m,k in options if truth[i,m,k]])
