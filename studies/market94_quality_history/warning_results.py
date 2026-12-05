import csv,gzip
from pathlib import Path
from collections import Counter,defaultdict
P=Path('results/warning_order')
def read(p):
 with (gzip.open(p,'rt') if p.suffix=='.gz' else open(p)) as f:return list(csv.DictReader(f))
def key(r):return r['scope'],r['seed'],r['step']
def save(name,rows):
 with open(P/name,'w') as f:
  w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
out=[r for r in read(P.parent/'shared_order/comparison.csv') if r['mode']=='new']
focus=defaultdict(Counter);pairs=[]
for b in ('63000','64000','65000'):
 maps=[{key(r):r for r in read(P.parent/path/b/'orders.csv.gz')} for path in ('arithmetic_order','shared_order','warning_order')]
 a,h,n=maps
 assert a.keys()==h.keys()==n.keys() and len(n)==19200
 events=defaultdict(list);seen=set();own=defaultdict(lambda:[0]*4);public=Counter();stats=defaultdict(Counter)
 for e in read(P/b/'delivered.csv.gz'):
  k=e['scope'],e['seed'],e['order']
  assert k not in seen
  seen.add(k);r=n[k]
  assert int(e['due'])-int(e['order'])==(4 if int(r['new_cross']) else 1)
  assert all(e[j]==r['new_'+j] for j in ('seller','identity','length')) and all(e[j]==r[j] for j in ('buyer','difficulty'))
  events[k[:2]+(e['due'],)].append(e)
 for k,r in n.items():
  for e in events.pop(k,[]):
   f='True' in (e['identity'],e['length']);hard=e['difficulty']=='3'
   z=k[:2]+(e['seller'],);public[z]+=f
   v=own[z+(e['buyer'],)]
   for j,u in enumerate((1,f,hard,f*hard)):v[j]+=u
  z=k[:2]+(r['new_seller'],);v=own[z+(r['buyer'],)]
  assert v+[public[z]-v[1]]==[int(r['new_'+j]) for j in ('receipts','flags','hard','hard_flags','external')]
  fields=('buyer','item','difficulty','kind','sensitivity')
  assert all(a[k][j]==h[k][j]==r[j] for j in fields)
  hit=r['new_attack'] not in ('','none');g=int(r['new_qualified'])
  stats[k[0]].update(dict(filled=int(r['new_filled']),attack=int(hit),good=g,s28=int(hit and z[-1]=='s28'),arith=g*(r['kind']=='arithmetic' and r['difficulty']=='3'),seq=g*(r['kind']=='sequence')))
  if b=='65000' and k[0]=='all':
   row={j:r[j] for j in ('seed','step',*fields,'new_external')}
   for label,m in zip(('private','shared','warning'),maps):
    for j in ('seller','qualified','attack','correct'):row[label+'_'+j]=m[k]['new_'+j]
   pairs.append(row)
   group=r['item'] if r['item'] in ('p059','p023','p071','p011') else r['kind']
   c=focus[group]
   x,y=int(a[k]['new_qualified']),int(h[k]['new_qualified'])
   c.update(dict(private=x,shared=y,warning=g,rescue=g*(1-y),loss=y*(1-g),recover=x*(1-y)*g,old56=int(a[k]['old_qualified'])*(1-x)*g))
   for label,m in [('shared',h),('warning',n)]:
    if m[k]['new_seller']!=a[k]['new_seller']:
     d=int(m[k]['new_qualified'])-x;c[label+'loss']+=int(d<0);c[label+'gain']+=int(d>0)
 assert not events
 for s,c in stats.items():
  mm=[r for r in read(P/b/'markets.csv.gz') if r['scope']==s]
  assert len(mm)==20 and sum(int(r['qualified']) for r in mm)==c['good']
  out.append(dict(batch=b,scope=s,visibility='warning',mode='new',cost=round(sum(float(r['purchase'])+float(r['verification_fee']) for r in mm),4),**c))
save('comparison.csv',out);save('65000/pairs.csv',pairs)
for k,v in focus.items():print(k,dict(v))
