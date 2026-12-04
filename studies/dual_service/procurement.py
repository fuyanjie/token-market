import csv,json,random
from pathlib import Path
from statistics import mean
D=Path(__file__).resolve().parent
orders=list(map(json.loads,(D/'orders.jsonl').read_text().splitlines()))
answers={}
for m in ('3b','7b'):
    records=[json.loads(l) for f in (D/'outputs'/m).glob('*.jsonl') for l in f.read_text().splitlines()]
    answers[m]={r['pool_task_id']:r for r in records}
    assert len(records)==len(answers[m])==len(orders)==192
for r in orders:
    pair=[answers[m][r['id']] for m in answers]
    assert pair[0]['prompt_sha256']==pair[1]['prompt_sha256']
    assert all(x['max_new_tokens']==1024 and x['gold']==r['gold'] for x in pair)
def correct(r,m):return int(answers[m][r['id']]['correct'])
rng=random.Random(1202)
history=[r for r in orders if r['split']=='history']
cal=[r for r in orders if r['split']=='calibration']
test=[r for r in orders if r['split']=='test']
rng.shuffle(test)
hist=[]
for src in sorted({r['source'] for r in history}):
    h=[r for r in history if r['source']==src];rng.shuffle(h)
    hist.extend((r,['3b','7b'][i%2]) for i,r in enumerate(h))
def estimate(m,source):
    prior=mean(correct(r,m) for r in cal)
    obs=[correct(r,m) for r,k in hist if k==m and (source is None or r['source']==source)]
    return (5*prior+sum(obs))/(5+len(obs))
rows=[]
for budget in (72,120,192):
    dp=[0]*(budget+1)
    for r in test:
        dp=[max(v,dp[b-1]+correct(r,'3b') if b>=1 else 0,dp[b-2]+correct(r,'7b') if b>=2 else 0) for b,v in enumerate(dp)]
    for policy in ('3B','7B','overall','source'):
        cash=budget; qualified=served=rescued=lost=upgrades=0
        for i,r in enumerate(test):
            if policy in ('3B','7B'):m=policy.lower()
            else:
                source=r['source'] if policy=='source' else None
                m='7b' if cash>len(test)-i and estimate('7b',source)>estimate('3b',source) else '3b'
            price=1+(m=='7b')
            if cash<price:continue
            cash-=price;served+=1;qualified+=correct(r,m)
            if m=='7b':
                upgrades+=1;delta=correct(r,m)-correct(r,'3b');rescued+=delta>0;lost+=delta<0
        rows.append(dict(budget=budget,policy=policy,served=served,qualified=qualified,spent=budget-cash,upgrades=upgrades,rescued=rescued,lost=lost,oracle=dp[-1]))
with (D/'procurement.csv').open('w') as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
