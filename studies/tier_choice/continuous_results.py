import csv
from collections import defaultdict,Counter
from pathlib import Path
p=Path(__file__).parent/'continuous'
def read(n):return csv.DictReader(open(p/(n+'.csv')))
def save(n,rows):
 with open(p/(n+'.csv'),'w') as f:
  w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
def group(r):return int(r['n']),r['policy'],(int(r['game'])-1)//5
stats=defaultdict(Counter);pairs={};parts=defaultdict(Counter);prev={};never=Counter()
for r in read('markets'):
 c=stats[group(r)]
 for k in ('bad_profit','spent','breach','per100'):c[k]+=float(r[k])/100
 assert int(r['filled'])==96
for r in read('rounds'):
 n,pol,b=group(r);c=stats[n,pol,b]
 t,a,o,e=[int(r[k]) for k in ('turn','down','orders','experienced')]
 key=(n,r['seed'],r['shop']);c['orders']+=o/100
 if t>=4:
  c['experienced' if e else 'cold']+=1
  c['willing' if e else 'cold_down']+=a
  if t>=5 and e and prev[key,pol]==(1,0) and not a:c['stop_after_zero']+=1
 prev[key,pol]=a,o
 if t==199 and not(e or o):never[n,pol]+=1
 if pol=='quality':pairs[key,t]=a,o
 else:
  x,y=pairs.pop((key,t));v=parts[n,b]
  v['behavior']+=(a-x)*(o+y)/200
  v['flow']+=(o-y)*(a+x)/200
assert not pairs
rows=[]
for (n,pol,b),c in stats.items():
 rows.append(dict(n=n,policy=pol,block=b+1,willing=round(100*c['willing']/c['experienced'],2) if c['experienced'] else '',cold=c['cold'],cold_down=c['cold_down'],never20=never[n,pol]/20,**{k:round(c[k],4) for k in ('orders','bad_profit','spent','breach','per100','stop_after_zero')}))
save('summary',rows)
for (n,b),v in parts.items():assert abs(sum(v.values())-stats[n,'reputation',b]['breach']+stats[n,'quality',b]['breach'])<1e-8
save('parts',[dict(n=n,block=b+1,**{k:round(z,4) for k,z in v.items()}) for (n,b),v in parts.items()])
