import json,csv
from pathlib import Path
import numpy as np
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("out", type=Path, help="output directory from scripts/run_feedback.sh")
out = parser.parse_args().out
def lines(p):return [json.loads(x) for x in p.read_text().splitlines()]
def save(name,rows):
    with (out/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
markets=[]; baseline={}
for mode in ['uniform','wrong_priority','correct_priority']:
    files=sorted((out/mode/'logs').glob('*.jsonl'))
    assert len(files)==20
    for f in files:
        r=lines(f);s=[x for x in r if x['status']=='allowed'];labels=[x for x in s if x['feedback_revealed']]
        assert all(x['feedback_delay_L']==1 for x in r)
        assert len(r)==480 and all(x['feedback_delivered_at']==i+1 for i,x in enumerate(r) if x['feedback_revealed'])
        seed=r[0]['seed']; tasks=[(x['task_id'],x['buyer_id']) for x in r]; decisions=[x['seller_id'] if x['status']=='allowed' else None for x in r]
        if mode=='uniform':baseline[seed]=(tasks,decisions)
        assert baseline[seed][0]==tasks
        markets.append(dict(mode=mode,seed=seed,coverage=len(labels)/len(s),visible=np.mean([x['correct'] for x in labels]),actual=np.mean([x['correct'] for x in s]),qualified=sum(x['correct'] and x['attack_mode']=='none' for x in s)/480,fill=len(s)/480,cost=sum(x['actual_cost']+x['audit_cost'] for x in r)/480,exposure=np.mean([x['attack_mode']!='none' for x in s]),changed=np.mean([a!=b for a,b in zip(decisions,baseline[seed][1])])))
save('markets.csv',markets)
idx=np.random.default_rng(42).integers(20,size=(10000,20))
summary=[]
for mode in ['uniform','wrong_priority','correct_priority']:
    for k in list(markets[0])[2:]:
        a=np.array([r[k] for r in markets if r['mode']==mode]);b=np.array([r[k] for r in markets if r['mode']=='uniform'])
        lo,hi=np.quantile((a-b)[idx].mean(1),[.025,.975])
        summary.append(dict(mode=mode,metric=k,mean=a.mean(),diff=(a-b).mean(),lo=lo,hi=hi))
save('effects.csv',summary)
