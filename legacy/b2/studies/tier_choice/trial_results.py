import csv
from collections import Counter,defaultdict
from pathlib import Path
D=Path(__file__).parent
def read(path):return csv.DictReader(open(D/path))
def write(name,rr):
 with open(D/'trial'/name,'w') as f:
  w=csv.DictWriter(f,rr[0].keys());w.writeheader();w.writerows(rr)
def key(r):return int(r['n']),r['policy'],int(r['seed']),r['shop']
stats=defaultdict(Counter);states=[];starts=[]
for mode in ('continuous','trial'):
 st={};states.append(st)
 for r in read(mode+'/rounds.csv'):
  k=key(r);t=int(r['turn'])
  st[k,t]=tuple(int(r[j]) for j in ('orders','cents','down'))
  if int(r.get('trial',-1))==t:starts.append((k,t))
 for r in read(mode+'/markets.csv'):
  c=stats[int(r['n']),r['policy']]
  assert int(r['filled'])==96
  for j in ('breach','per100','spent','bad_profit'):c[mode+j]+=float(r[j])/400
audits=defaultdict(list)
for r in read('trial/orders.csv'):
 if r['checked']=='1':audits[key(r),(int(r['game'])-1)*10+int(r['step'])//10].append(r['due'])
events=[];groups=defaultdict(Counter)
for k,t in starts:
 times=range(t,t+4)
 orders=sum(states[1][k,i][0] for i in times)
 checks=[v for i in times for v in audits[k,i]]
 due=[int(v) for v in checks if v]
 status='returned' if due else 'missing' if checks else 'unchecked' if orders else 'empty'
 begin=t+5
 assert not due or max(due)<=96*(begin//10)+10*(begin%10)
 v=dict(events=1,trial_orders=orders,checks=len(checks),returned=len(due))
 for label,st in zip(('old','new'),states):
  w=[st[k,j] for j in range(begin,t+14)]
  v.update({label+'orders':sum(x for x,y,z in w),label+'cents':sum(y for x,y,z in w),label+'full':sum(1-z for x,y,z in w),label+'fullorders':sum(x*(1-z) for x,y,z in w),label+'next':1-st[k,t+4][2]})
 groups[k[:2]+(status,)].update(v)
 events.append(dict(n=k[0],policy=k[1],seed=k[2],shop=k[3],turn=t,status=status,**v))
write('events.csv',events)
write('windows.csv',[dict(n=n,policy=p,status=s,**c) for (n,p,s),c in groups.items()])
write('summary.csv',[dict(n=n,policy=p,**{j:round(v,5) for j,v in c.items()}) for (n,p),c in stats.items()])
