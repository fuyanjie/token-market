import csv, json, sys, gzip
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np

out=Path(__file__).resolve().parent
import run_quality as q

def model():
    global learner, fallback
    f=q.rows(q.SOURCE/'export/features_train.csv')
    y=q.rows(q.SOURCE/'export/labels_train.csv')
    assert len(f)==len(y)==5017 and {int(r['seed']) for r in f}==set(range(14))
    assert all(all(a[k]==b[k] for k in ('run_id','seed','task_id','seller_key')) for a,b in zip(f,y))
    fallback=q.compute_billed_token_fallbacks(f,y)
    learner=q.TwoStageRecommender('gbdt',.9,*fallback).fit(f,[int(r['y_correct_clean']) for r in y])
def generate(job):
    s,m,t=job
    _,rows=q.experiment(s,m,t,learner,fallback)
    return (s,m,t),[(r['task'],r['cost'],r['served'],r['clean']) for r in rows]
def collect(pool,jobs):
    runs=dict(pool.map(generate,jobs))
    for seed in {k[0] for k in jobs}:
        seq={tuple(v[0] for v in rows) for k,rows in runs.items() if k[0]==seed}
        assert len(seq)==1 and len(next(iter(seq)))==480
    return runs
def measure(rows,cap):
    spend=0.; served=clean=0
    for i,(_,bill,fill,ok) in enumerate(rows,1):
        assert bill>=0 and ok<=fill
        spend+=bill;served+=fill;clean+=ok
        if spend>=cap: break
    return dict(spend=spend,served=served,clean=clean,through=i,per100=clean/4.8,quality=clean/served if served else 0.)
def save(name,rows):
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
if __name__=='__main__':
    arms=[('t5_gbdt',t) for t in q.TAUS]+[('cheapest_eligible',None),('strongest_eligible',None)]
    with ProcessPoolExecutor(max_workers=2,initializer=model) as pool:
        cal=collect(pool,[(s,m,t) for s in range(300,305) for m,t in arms])
        cap=.75*min(np.mean([sum(row[1] for row in cal[s,m,t]) for s in range(300,305)]) for m,t in arms)
        tau=max(q.TAUS,key=lambda t:np.mean([measure(cal[s,'t5_gbdt',t],cap)['clean'] for s in range(300,305)]))
        save('calibration.csv',[dict(seed=s,method=m,tau=t,**measure(rows,cap)) for (s,m,t),rows in cal.items()])
        (out/'locked.json').write_text(json.dumps(dict(cap=cap,tau=tau)))
        print('locked',cap,tau,flush=True)
        test=collect(pool,[(s,m,t) for s in range(320,340) for m,t in [('t5_gbdt',tau),*arms[-2:]]])
    results=[dict(seed=s,method=m,tau=t,**measure(rows,cap)) for (s,m,t),rows in test.items()]
    save('markets.csv',results)
    with gzip.open(out/'orders.jsonl.gz','wt') as f:
        for (s,m,t),rows in test.items():
            print(json.dumps([s,m,t,rows],separators=(',',':')),file=f)
    def vals(m,k):return np.array([r[k] for r in results if r['method']==m])
    diffs=[]
    for m,_ in arms[-2:]:
        delta=vals('t5_gbdt','per100')-vals(m,'per100')
        ci=np.quantile(np.random.default_rng(20261128).choice(delta,(10000,20)).mean(1),[.025,.975])
        diffs.append(dict(reference=m,delta=delta.mean(),lo=ci[0],hi=ci[1]))
    save('effects.csv',diffs)
    gap=max(np.ptp([r['spend'] for r in results if r['seed']==s])/cap for s in range(320,340))
    print('maximum spend spread',gap,'minimum spend',min(r['spend'] for r in results),flush=True)
    assert gap<=.05 and all(r['spend']>=cap for r in results)
