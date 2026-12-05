import csv,gzip
from pathlib import Path
from collections import Counter,defaultdict
P=Path('results/shared_order')
def read(p):
 with (gzip.open(p,'rt') if p.suffix=='.gz' else open(p)) as f:return list(csv.DictReader(f))
def key(r):return r['scope'],r['seed'],r['step']
out=[]
for b in ('63000','64000','65000'):
 prev={}
 for vis,path in [('private',P.parent/'arithmetic_order'/b),('shared',P/b)]:
  shared=vis=='shared'
  rows=read(path/'orders.csv.gz')
  assert len(rows)==len(set(map(key,rows)))==19200
  markets=read(path/('markets.csv.gz' if shared else 'markets.csv'))
  events=defaultdict(list);counts=defaultdict(lambda:[0]*4)
  if shared:
   source={key(r):r for r in rows}
   for e in read(path/'delivered.csv.gz'):
    s,t,m=e['scope'],e['seed'],e['mode']
    r=source[s,t,e['order']]
    assert int(e['due'])-int(e['order'])==(4 if r[m+'_cross']=='1' else 1)
    assert all(e[k]==r[m+'_'+k] for k in ('seller','identity','length'))
    events[s,t,e['due']].append(e)
  stats=defaultdict(Counter);focus=Counter()
  for r in rows:
   s,t,i=key(r)
   if shared:
    a=prev[key(r)]
    assert all(a[k]==r[k] for k in ('buyer','item','difficulty','kind','sensitivity'))
    for e in events.pop(key(r),[]):
     v=counts[s,t,e['mode'],e['seller']]
     f='True' in (e['identity'],e['length']);h=e['difficulty']=='3'
     for j,n in enumerate((1,f,h,h*f)):v[j]+=n
   else:prev[key(r)]=r
   for m in ('old','new'):
    shop=r[m+'_seller'];g=int(r[m+'_qualified']);hit=r[m+'_attack'] not in ('','none')
    hard=r['kind']=='arithmetic' and r['difficulty']=='3'
    seq=r['kind']=='sequence'
    if shared:
     assert counts[s,t,m,shop]==[int(r[m+'_'+k]) for k in ('receipts','flags','hard','hard_flags')]
     if s=='all' and m=='new':
      if shop=='s28' and hit:focus[r['new_status_hint']]+=1
      if shop=="s28":focus["orders_"+r["new_status_hint"]]+=1
      if a["new_seller"]=="s28" and a["new_attack"]!="none" and not (a["old_seller"]=="s28" and a["old_attack"]!="none"):focus["still_s28" if shop=="s28" and hit else "else_attack" if hit else "clean"]+=1
      if seq and a['old_qualified']=='1' and a['new_qualified']=='0':focus['rescued']+=g
      if hard and a['old_qualified']=='0' and a['new_qualified']=='1':focus['kept']+=g;focus['gains']+=1
    stats[s,m].update(dict(filled=int(r[m+'_filled']),good=g,attack=int(hit),s28=int(hit and shop=='s28'),arith=g*hard,seq=g*seq))
  assert not events
  for (s,m),c in stats.items():
   mm=[r for r in markets if r['scope']==s and r['mode']==m]
   assert len(mm)==20 and sum(int(r['qualified']) for r in mm)==c['good']
   cost=round(sum(float(r['purchase'])+float(r['verification_fee']) for r in mm),4)
   out.append(dict(batch=b,scope=s,visibility=vis,mode=m,cost=cost,**c))
  if shared:print(b,focus)
with open(P/'comparison.csv','w') as f:
 w=csv.DictWriter(f,out[0].keys());w.writeheader();w.writerows(out)
