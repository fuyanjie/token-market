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
def branch(seed,size,hide):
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
   for game in range(20):
    audits=set(random.Random(f'audit-{seed+game}').sample(range(96),19))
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
       v=dict(**context,trial=trial,experienced=int(ever[sid]>0),turn=turn,shop=sid,down=down,orders=0,cents=0,full_mean=means[0],down_mean=means[1])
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
      ever[sid]+=1;action[sid]['orders']+=1
      action[sid]['cents']+=profit
     due=None
     if j in audits:
      cross=s.jurisdiction!=b.jurisdiction
      if not cross or random.Random(f'audit-return-{seed+game}-{j}').random()<.2:
       due=game*96+j+(4 if cross else 1);pending[due].append((sid,d,ok,breach,game*96+j))
     c=counts[sid]
     metrics=dict(filled=1,spent=bill[sid]/100,good=ok*(1-breach),breach=breach,bad_profit=profit*int(sid in bad)/100)
     tot.update(metrics);sales[sid].update(orders=1,profit=profit/100)
     ledger.append(dict(**context,step=j,item=t.task_id,buyer=b.id,shop=sid,model=m,checked=int(j in audits),due=due,prior_checks=c['total'],warnings=c['bad'],correct=ok,**metrics))
    summary.append(dict(**context,**tot,per100=100*tot['good']/96))
    for sid in bill:stores.append(dict(**context,shop=sid,down=int(sid in bad),orders=sales[sid]['orders'],profit=sales[sid]['profit']))
 return ledger
archive=defaultdict(list)
for r in csv.DictReader(open(out/'orders.csv')):
 if r['policy']=='reputation':archive[int(r['seed']),int(r['n'])].append(r)
def pos(t):return t//10*96+t%10*10
results=[];trace=[]
for e in csv.DictReader(open(out/'events.csv')):
 if e['policy']!='reputation' or e['status']!='returned':continue
 seed,n,t=map(int,(e['seed'],e['n'],e['turn']));sid=e['shop']
 a=branch(seed,n,-1)
 for x,y in zip(a,archive[seed,n]):
  assert all(str(x[k])==y[k] for k in ('shop','good','spent','breach','warnings','prior_checks','bad_profit'))
 origins=[i for i in range(pos(t),pos(t+4)) if a[i]['shop']==sid and a[i]['due']]
 assert len(origins)==1
 i=origins[0];due=a[i]['due']
 b=branch(seed,n,i)
 assert a[:due]==b[:due] and not a[i]['breach']
 turn=due//96*10+due%96//10
 warnings=sum(x['shop']==sid and x['breach'] and x['due'] is not None and x['due']<=due for x in a[:due])
 for window,lo,hi in [('arrival',due,pos(turn+9)),('previous',pos(t+5),pos(t+14))]:
  row=dict(n=n,seed=seed,shop=sid,start=t,origin=i,due=due,prior=warnings,window=window)
  for name,arm in [('show',a),('hide',b)]:
   ss=arm[lo:hi];own=[x for x in ss if x['shop']==sid]
   row.update({name+'orders':len(own),name+'profit':round(sum(x['bad_profit'] for x in own),2),name+'down':sum(x['breach'] for x in own),name+'breach':sum(x['breach'] for x in ss),name+'good':sum(x['good'] for x in ss)})
  row['switch']=sum(a[j]['shop']!=b[j]['shop'] for j in range(lo,hi))
  results.append(row)
  if window=='previous':
   for j in range(lo,hi):
    if a[j]['shop']==sid:trace.append(dict(seed=seed,step=j,item=a[j]['item'],show=sid,hide=b[j]['shop'],down=a[j]['breach']))
write_csv(D/'visibility.csv',results);write_csv(D/'visibility_ten.csv',trace)
for n in (3,6):
 for w in ('arrival','previous'):
  rr=[r for r in results if r['n']==n and r['window']==w]
  print(n,w,[r['prior'] for r in rr],[round(sum(r[k] for r in rr),2) for k in list(rr[0])[8:]])
