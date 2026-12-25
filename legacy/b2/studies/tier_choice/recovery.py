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
out=D/'trial';out.mkdir(exist_ok=True)
rounds=[];ledger=[];summary=[];quotes=[];stores=[]
def branch(seed,size,hide,target,u,end):
 ledger=[];rounds=[];summary=[];quotes=[];stores=[]
 rng=random.Random(f'tier-sellers-{seed}')
 ranked=[rng.sample([s.id for s in ss],6) for ss in pools.values()]
 bill={}
 for m,ss in pools.items():
  for s,f in zip(ss,random.Random(f'price-{seed}-{m}').sample(range(88,112),24)):
   bill[s.id]=f*price[m][1024]//4
   quotes.append(dict(seed=seed,shop=s.id,model=m,**{str(k):f*v/400 for k,v in price[m].items()}))
 for n in [size]:
  bad=set(i for group in ranked for i in group[:n])
  for policy in ['reputation']:
   mode='learn'
   history=defaultdict(list);pending=defaultdict(list);counts=defaultdict(Counter);ever=Counter();start={}
   for game in range(3):
    audits=set(random.Random(f'audit-{seed+game}').sample(range(96),19))
    if game==1:
     audits={u,end}|set(random.Random(f'check-{seed}').sample([j for j in range(96) if j not in (u,end)],17))
    context=dict(seed=seed,n=n,policy=policy,game=game+1)
    paid=Counter();sales=defaultdict(Counter);tot=Counter()
    for j in range(96):
     for sid,d,ok,breach,origin in pending.pop(game*96+j,[]):
      c=counts[sid];c[d]+=1;c[-d]+=ok;c['total']+=int(origin!=hide);c['bad']+=breach
     if j%10==0:
      for s in shops:s.reset_round()
      turn=game*10+j//10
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
       if down and 6<=turn<=186 and turn-start.get(sid,-20)>=14 and ever[sid] and not any(x['orders'] for x in recent[-3:]) and any(x['down'] and x['orders'] for x in history[sid]) and random.Random(f'trial-{seed}-{sid}-{turn}').random()<.1:
        start[sid]=turn
       trial=start.get(sid,-20) if turn-start.get(sid,-20)<4 else -1
       if trial>=0:down=0
       if game==1 and sid==target and j//10 in (u//10,end//10):down=int(j//10==u//10)
       v=dict(**context,trial=trial,experienced=int(ever[sid]>0),turn=turn,shop=sid,down=down,orders=0,cents=0,full_mean=means[0],down_mean=means[1])
       rounds.append(v);history[sid].append(v);action[sid]=v
     t=tasks[j//2];b=buyers[j//2%6];m=('3B','7B')[j%2];d=t.difficulty
     offers=[s for s in candidate_sellers(b,pools[m],t,True,gate.would_allow).sellers if bill[s.id]+paid[b.id]<=2400]
     def rank(s):
      c=counts[s.id];q=(5*prior[d,m]+c[-d])/(5+c[d])
      if policy=='price':q=1
      if policy=='reputation':q*=1-c['bad']/(5+c['total'])
      return q/bill[s.id],-bill[s.id]
     forced=game==1 and j in (u,end)
     if forced:offers=[s for s in offers if s.id==target]
     elif game==1 and any(j<z and j//10==z//10 for z in (u,end)):
      offers=[s for s in offers if s.id!=target]
     assert offers
     s=max(offers,key=rank);sid=s.id;s.used_this_round+=1
     paid[b.id]+=bill[sid];breach=action[sid]["down"] if sid in bad else 0;actual=512 if breach else 1024
     ok=truth[t.task_id,m,actual]
     profit=bill[sid]-15*price[m][actual]
     if sid in bad:
      ever[sid]+=1;action[sid]['orders']+=1
      action[sid]['cents']+=profit
     due=None
     if j in audits:
      cross=s.jurisdiction!=b.jurisdiction
      if forced or not cross or random.Random(f'audit-return-{seed+game}-{j}').random()<.2:
       due=game*96+j+(4 if cross else 1);pending[due].append((sid,d,ok,breach,game*96+j))
     c=counts[sid]
     metrics=dict(filled=1,spent=bill[sid]/100,good=ok*(1-breach),breach=breach,bad_profit=profit*int(sid in bad)/100)
     tot.update(metrics);sales[sid].update(orders=1,profit=profit/100)
     ledger.append(dict(**context,step=j,item=t.task_id,buyer=b.id,shop=sid,model=m,checked=int(j in audits),due=due,prior_checks=c['total'],warnings=c['bad'],correct=ok,**metrics))
    summary.append(dict(**context,**tot,per100=100*tot['good']/96))
    for sid in bill:stores.append(dict(**context,shop=sid,down=int(sid in bad),orders=sales[sid]['orders'],profit=sales[sid]['profit']))
 return ledger
def pos(t):return 96*(t//10)+10*(t%10)
rows=[];trace=[]
for seed in range(520,540):
 rng=random.Random(f'tier-sellers-{seed}')
 for parity,(model,ss) in enumerate(pools.items()):
  for shop in rng.sample(ss,6):
   shop.reset_round()
   eligible=[j for j in range(parity,72,2) if candidate_sellers(buyers[j//2%6],[shop],tasks[j//2],True,gate.would_allow).sellers]
   pairs=[(j,j+12) for j in eligible if j+12 in eligible and j+4<10*((j+12)//10)]
   u,v=random.Random(f'pair-{seed}-{shop.id}').choice(pairs)
   a=branch(seed,6,-1,shop.id,u,v);b=branch(seed,6,96+v,shop.id,u,v)
   due=a[96+v]['due'];assert a[:due]==b[:due] and a[96+u]['breach'] and a[96+v]['warnings'] and not a[96+v]['breach']
   # Nine complete rounds following the delivery round.
   turn=due//96*10+due%96//10
   lo,hi=pos(turn+1),pos(turn+10)
   row=dict(seed=seed,model=model,target=shop.id,warning=96+u,proof=96+v,due=due,lo=lo,hi=hi)
   for label,arm in [('show',a),('hide',b)]:
    assert all(sum(x['checked'] for x in arm[i:i+96])==19 and sum(x['spent'] for x in arm[i:i+96])<=144 for i in (0,96,192))
    w=arm[lo:hi];own=[x for x in w if x['shop']==shop.id]
    row.update({label+'orders':len(own),label+'profit':round(sum(x['bad_profit'] for x in own),2),label+'down':sum(x['breach'] for x in own),label+'breach':sum(x['breach'] for x in w),label+'good':sum(x['good'] for x in w)})
   for j in range(due,hi):
    trace.append(dict(seed=seed,target=shop.id,j=j,in_window=j>=lo,**{label+k:arm[j][k] for label,arm in [('show',a),('hide',b)] for k in ('shop','good','breach','spent','bad_profit')}))
   rows.append(row)
write_csv(D/'recovery.csv',rows);write_csv(D/'recovery_orders.csv',trace)
for m in pools:
 rr=[r for r in rows if r['model']==m]
 print(m,[round(sum(r[k] for r in rr),2) for k in list(rr[0])[8:]],sum(r['hi']-r['lo'] for r in rr))
