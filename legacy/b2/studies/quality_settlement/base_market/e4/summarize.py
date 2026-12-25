import csv,random,statistics as st
from pathlib import Path
D=Path(__file__).resolve().parent
def read(name):return list(csv.DictReader((D/name).open()))
def avg(g,k):return st.mean(float(r[k]) for r in g)
def out(*vals):print(' '.join(str(round(v,4)) if isinstance(v,float) else str(v) for v in vals))
proof=read('proof.csv')
for arm in sorted(set(r['arm'] for r in proof)):
 g=[r for r in proof if r['arm']==arm]
 out(arm,*[avg(g,k) for k in ('clean','cert','paid','delta_clean','delta_cert','delta_paid')])
if not (D/'markets.csv').exists():quit()
ms=read('markets.csv');ds=read('paired.csv')
for k in sorted({(r['forward'],r['route'],r['contract']) for r in ms}):
 g=[r for r in ms if (r['forward'],r['route'],r['contract'])==k]
 out(k,avg(g,'fill'),avg(g,'clean')/4.8,avg(g,'eligible'),avg(g,'downgrade'),avg(g,'cost'))
 if k[:2]==('1','1'):
  for comp in ['routing','future','bonus']:
   q=[r for r in ds if (r['forward'],r['route'],r['contract'],r['comparison'])==(*k,comp)]
   diff=[sum(float(r[s]) for s in ['same','switch','coverage'])/4.8 for r in q]
   rng=random.Random(12);bs=sorted(st.mean(rng.choices(diff,k=20)) for _ in range(5000))
   out(comp,*[avg(q,s) for s in ['same','switch','coverage','switch_count','action_changes']],st.mean(diff),bs[125],bs[4874])
