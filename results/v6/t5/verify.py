import csv,gzip,json,statistics
from pathlib import Path
from collections import defaultdict
out=Path(__file__).resolve().parent
lock=json.loads((out/'locked.json').read_text())
cap=lock['cap']
with (out/'markets.csv').open() as f:
    results={(int(r['seed']),r['method']):r for r in csv.DictReader(f)}
assert len(results)==60
summary=defaultdict(list)
with gzip.open(out/'orders.jsonl.gz','rt') as f:
    for line in f:
        seed,method,tau,rows=json.loads(line)
        assert len(rows)==480 and len({r[0] for r in rows})==480
        r=results[seed,method]
        n=int(r['through'])
        prefix=rows[:n]
        cost=sum(x[1] for x in prefix)
        assert cost-prefix[-1][1]<cap<=cost
        assert abs(cost-float(r['spend']))<1e-12
        assert sum(x[2] for x in prefix)==int(r['served'])
        assert sum(x[3] for x in prefix)==int(r['clean'])
        summary[method].append([cost,int(r['served']),int(r['clean']),float(r['per100']),float(r['quality'])*100,n])
print(lock)
for m,vals in summary.items():print(m,[round(statistics.mean(v),4) for v in zip(*vals)])
print((out/'effects.csv').read_text())
