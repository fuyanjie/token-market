import csv
import hashlib
import json
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

out = Path(__file__).resolve().parent
src = out / 'inputs'
def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))
def write(name, rows):
    with (out/name).open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
def key(row):
    return hashlib.sha256(f"{row['run_id']}|{row['seller_id']}".encode()).hexdigest()[:12]

pred = {(r['method'], int(r['seed']), r['seller_key']): r for r in read(src/'t4_scores.csv')}
methods = ('pilot', 'fixed_audit_a0.10')
arms = ('random', 'A', 'B')
markets, candidates, effects = [], [], []
with tarfile.open(src/'raw_logs.tar.gz') as tar:
    for method in methods:
        folder = src/'t4'/method
        training = [int(r['fraud_future']) for r in read(folder/'labels_train.csv') if r['fraud_future'] != '']
        prior = np.mean(training)
        for seed in range(62,80):
            raw = list(map(json.loads, tar.extractfile(f't4/logs/{method}__pi1__seed{seed}.jsonl')))
            history = {key(r) for r in raw if r['round'] < 32 and r['seller_id'] is not None}
            rows = [r for r in raw if 32 <= r['round'] < 48 and r['status']=='allowed']
            ids = [key(r) for r in rows]
            assert len({r['purchase_id'] for r in rows}) == len(rows)
            assert all((k in history) == ((method, seed, k) in pred) for k in ids)
            n = len(rows)//10
            assert n > 0
            truth = [r['attack_mode'] != 'none' for r in rows]
            for arm in arms:
                hit = 0.
                miss_seller = defaultdict(lambda: 1.)
                for block in range(n):
                    indices = range(block*10, block*10+10)
                    scores = {i: (0. if arm=='random' else float(pred[(method,seed,ids[i])][arm]) if ids[i] in history else prior) for i in indices}
                    best = max(scores.values())
                    winners = [i for i in indices if scores[i]==best]
                    counts = Counter(ids[i] for i in winners if truth[i])
                    for seller, count in counts.items():
                        miss_seller[seller] *= 1-count/len(winners)
                    hit += sum(counts.values())/len(winners)
                    for i in indices:
                        candidates.append(dict(method=method,seed=seed,arm=arm,block=block,order=rows[i]['purchase_id'],
                            score=scores[i],pick_probability=int(i in winners)/len(winners),attack=int(truth[i])))
                markets.append(dict(method=method,seed=seed,arm=arm,orders=len(rows),attacks=sum(truth),tail=len(rows)%10,
                    cold=sum(k not in history for k in ids),slots=n,hits=hit,per10=10*hit/n,clean=n-hit,
                    distinct=sum(1-v for v in miss_seller.values())))
write('markets.csv',markets)
write('order_probabilities.csv',candidates)
for method in methods:
    def data(a):
        return [r for r in markets if r['method']==method and r['arm']==a]
    r=data('random')
    print(method,'orders,attacks,slots,tail,cold,zero:',*[sum(v[k] for v in r) for k in ['orders','attacks','slots','tail','cold']],sum(v['attacks']==0 for v in r))
    for a in arms:
        vals=data(a)
        print(a,*[round(np.mean([v[k] for v in vals]),3) for k in ['per10','clean','distinct']])
    for a,b in [('B','A'),('B','random'),('A','random')]:
        d=np.array([x['per10']-y['per10'] for x,y in zip(data(a),data(b))])
        lo,hi=np.quantile(np.random.default_rng(20261128).choice(d,(10000,len(d))).mean(1),[.025,.975])
        effects.append(dict(method=method,comparison=f'{a}-{b}',delta=d.mean(),lo=lo,hi=hi))
        print(effects[-1])
write('effects.csv',effects)
