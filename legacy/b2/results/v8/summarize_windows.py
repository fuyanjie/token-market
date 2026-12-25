import csv,gzip
from pathlib import Path
from collections import defaultdict
p=Path(__file__).resolve().parent
groups=defaultdict(dict)
for r in csv.DictReader(gzip.open(p/'window_orders.csv.gz','rt')):
    groups[int(r['seed'])//100,r['mode']][r['seed'],r['step']]=r
rows=[]
for (group,mode),orders in sorted(groups.items()):
    served=[r for r in orders.values() if int(r['served'])]
    baseline=groups[group,'window_best']
    diff=defaultdict(int)
    for k,r in orders.items():
        b=baseline[k]
        why='sale' if r['served']!=b['served'] else 'switch' if r['seller']!=b['seller'] else 'same'
        delta=int(r['clean'])-int(b['clean'])
        diff[why]+=delta
        if why=='switch':diff['won']+=int(delta>0);diff['lost']+=int(delta<0)
    bias=100*sum(float(r['score'])-int(r['correct']) for r in served)/len(served)
    rows.append(dict(group=group,arm=mode,served=len(served),clean=sum(int(r['clean']) for r in served),bias_pp=round(bias,2),new_sale_net=diff['sale'],switch_won=diff['won'],switch_lost=diff['lost'],same_net=diff['same']))
with (p/'window_summary.csv').open('w') as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
