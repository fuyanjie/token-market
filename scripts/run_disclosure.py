"""Paired equal-spend evaluation. Run in a fresh output directory."""
import argparse
import csv
import gzip
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_t5_eval as tm
from tokenmarket.disclosure import MODES


def run(job):
    seed, out = job
    base = tm.load_config(str(ROOT/'configs/v1.0/scale.yaml'))
    market = {}
    for mode in MODES:
        cfg = tm._t5_cfg(base, .2, seed)
        cfg['market']['feedback'].update(mode='delayed_sparse',delay_L=1,rule='uniform')
        cfg['market']['quality_disclosure'] = mode
        pool, cache, stats = tm._get_prepared(cfg,str(ROOT/'cache/llm_outputs.jsonl'))
        be = tm.build_backends(cfg,{s['backend'] for s in cfg['sellers']},cache)
        log=tm._MemLog()
        tm.run_single(cfg,'posted_price','t5_recommender_compliant',seed,be,
                      tm.Reputation(cfg['models'],stats),log,pool)
        rows=[]
        count=Counter()
        pending={}
        for i,r in enumerate(log.records):
            if i in pending:
                count[pending.pop(i)] += 1
            sid=r['seller_id']
            served=r['status']=='allowed'
            attacked=served and r['attack_mode']!='none'
            if r.get('feedback_revealed'):
                assert r['feedback_delivered_at']==i+1
                pending[i+1]=sid
            rows.append(dict(task=r['task_id'],seller=sid,n_seen=count[sid],served=int(served),attack=int(attacked),
                             clean=int(served and r['correct'] and not attacked),bill=r['actual_cost']+r['audit_cost']))
        assert len(rows)==480 and len(set(r['task'] for r in rows))==480
        market[mode]=rows
    assert all([r['task'] for r in rows]==[r['task'] for r in market['listing']] for rows in market.values())
    with gzip.open(out/f'{seed}.json.gz','wt') as f:json.dump(market,f)
    return seed,market


def summarize(rows,cap):
    spend=0
    for n,r in enumerate(rows,1):
        spend+=r['bill']
        if spend>=cap:break
    prefix=rows[:n]
    count=lambda k:sum(r[k] for r in prefix)
    served=count('served');clean=count('clean')
    return dict(spend=spend,served=served,clean=clean,per100=clean/4.8,fill=served/480,
                clean_served=clean/served,attack=count('attack')/served,
                thin=sum(r['served'] and r['n_seen']<3 for r in prefix)/served,through=n)

def save(path,rows):
    with path.open('w') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(2) as pool:
        cal=dict(pool.map(run,[(s,out) for s in range(500,505)]))
        cap=.75*min(mean(sum(r['bill'] for r in m[k]) for m in cal.values()) for k in MODES)
        (out/'locked.json').write_text(json.dumps(dict(cap=cap)))
        print('locked',cap,flush=True)
        results=[]
        for seed,market in pool.map(run,[(s,out) for s in range(520,540)]):
            measures=[dict(seed=seed,mode=k,**summarize(market[k],cap)) for k in MODES]
            results.extend(measures)
            print('done',seed,flush=True)
    save(out/'markets.csv',results)
    cols=list(results[0])[2:]
    arr={m:{k:np.array([r[k] for r in results if r['mode']==m]) for k in cols} for m in MODES}
    spread=max(np.ptp([arr[m]['spend'][i] for m in MODES])/cap for i in range(20))
    assert spread<=.05 and min(r['spend'] for r in results)>=cap
    print('max spread',spread)
    save(out/'means.csv',[dict(mode=m,**{k:v.mean() for k,v in arr[m].items()}) for m in MODES])
    ix=np.random.default_rng(20261128).integers(0,20,(10000,20))
    effects=[]
    for m,b in [('rate','listing'),('rate_count','listing'),('tier','listing'),('rate_count','rate'),('tier','rate')]:
        for k in cols:
            d=arr[m][k]-arr[b][k]
            l,h=np.quantile(d[ix].mean(1),[.025,.975])
            effects.append(dict(mode=m,ref=b,metric=k,diff=d.mean(),lo=l,hi=h))
    save(out/'effects.csv',effects)
