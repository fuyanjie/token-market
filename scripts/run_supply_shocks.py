"""Run from scripts/ in an isolated copy of the v6 matched-order environment."""
import csv
import hashlib
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from run_disclosure import ROOT, tm
import tokenmarket.sim as sim

CAP = 4.952408391600001
CONDITIONS = ('base','batch_cap','one_out','cluster_out')
ORIGINAL = sim.candidate_sellers

def domain(sid):
    # Hypothetical infrastructure groups. Independent of quality and history.
    return int(hashlib.sha256(sid.encode()).hexdigest(),16) % 4

def episode(args):
    seed, condition = args
    calls = 0
    def candidates(*args, **kw):
        nonlocal calls
        candidates = ORIGINAL(*args, **kw)
        step = calls
        calls += 1
        kept = []
        for s in candidates.sellers:
            unavailable = False
            if 120 <= step < 200:
                if condition == 'one_out':
                    unavailable = s.id == 's00'
                if condition == 'cluster_out':
                    unavailable = domain(s.id) == domain('s00')
                if condition == 'batch_cap':
                    unavailable = s.used_this_round >= 1
            if not unavailable:
                kept.append(s)
        candidates.sellers[:] = kept
        return candidates
    sim.candidate_sellers = candidates
    base = tm.load_config(str(ROOT/'configs/v1.0/scale.yaml'))
    cfg = tm._t5_cfg(base,.2,seed)
    cfg['market']['feedback'].update(mode='delayed_sparse',delay_L=1,rule='uniform')
    cfg['market'].update(quality_disclosure='type_tier',paired_disclosure_schedule=True)
    pool,cache,stats=tm._get_prepared(cfg,str(ROOT/'cache/llm_outputs.jsonl'))
    be=tm.build_backends(cfg,{s['backend'] for s in cfg['sellers']},cache)
    log=tm._MemLog()
    tm.run_single(cfg,'posted_price','t5_recommender_compliant',seed,be,tm.Reputation(cfg['models'],stats),log,pool)
    assert calls==len(log.records)==480
    spend=0
    stats=Counter()
    trace=[]
    order_ids=[]
    for i,r in enumerate(log.records):
        order_ids.append(r['task_id'])
        if stats['stopped']:continue
        bill=r['actual_cost']+r['audit_cost']
        if spend+bill>CAP:
            stats['stopped']=1
            continue
        spend+=bill
        served=r['status']=='allowed'
        clean=int(served and r['correct'] and r['attack_mode']=='none')
        stats['served']+=served
        stats['clean']+=clean
        phase='pre' if i<120 else 'shock' if i<200 else 'post'
        stats[phase]+=clean
        if served:
            trace.append([seed,condition,i,r['task_type'],r['difficulty'],r['seller_id'],int(r['correct']),clean,int(r['feedback_revealed']),r['expected_cost'],bill])
    return [seed,condition,spend,*[stats[k] for k in ('served','clean','pre','shock','post')],hashlib.sha256(str(order_ids).encode()).hexdigest()],trace

if __name__=='__main__':
    jobs=[(s,c) for s in range(700,720) for c in CONDITIONS]
    results=Path('probe_results');results.mkdir()
    with (results/'markets.csv').open('w') as f,(results/'base_orders.csv').open('w') as g,ProcessPoolExecutor(4) as ex:
        a,b=csv.writer(f),csv.writer(g)
        a.writerow('seed condition spend served clean pre shock post order_hash'.split())
        b.writerow('seed condition index type difficulty seller correct clean label expected bill'.split())
        for row,trace in ex.map(episode,jobs):
            a.writerow(row)
            if row[1]=='base': b.writerows(trace)
