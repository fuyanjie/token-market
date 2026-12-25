import csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from run_disclosure import ROOT, tm

CAP = 4.952408391600001
OUT = ROOT / 'type_results'

def run(seed):
    base = tm.load_config(str(ROOT/'configs/v1.0/scale.yaml'))
    arms = []
    for mode in ('tier','type_tier'):
        cfg = tm._t5_cfg(base, .2, seed)
        cfg['market']['feedback'].update(mode='delayed_sparse',delay_L=1,rule='uniform')
        cfg['market'].update(quality_disclosure=mode,paired_disclosure_schedule=True)
        pool, cache, stats = tm._get_prepared(cfg,str(ROOT/'cache/llm_outputs.jsonl'))
        be = tm.build_backends(cfg,{s['backend'] for s in cfg['sellers']},cache)
        log = tm._MemLog()
        tm.run_single(cfg,'posted_price','t5_recommender_compliant',seed,be,tm.Reputation(cfg['models'],stats),log,pool)
        rows = {}
        spend = 0
        stopped = False
        for r in log.records:
            bill = r['actual_cost'] + r['audit_cost']
            if spend + bill > CAP:
                stopped = True
            active = not stopped and r['status']=='allowed'
            if not stopped:
                spend += bill
            rows[r['task_id']] = (r['task_type'], r['seller_id'] if active else '',int(active and r['correct']),int(active and r['correct'] and r['attack_mode']=='none'),bill if not stopped else 0,int(active and r['audited']),int(active and r['feedback_revealed']))
        assert len(rows)==480 and spend<=CAP
        arms.append(rows)
    a,b=arms
    assert list(a)==list(b)
    with (OUT/f'{seed}.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow(['seed','task','type']+[k+'_'+m for m in ('overall','type') for k in ('seller','correct','clean','bill','audit','label')])
        for key in a:
            assert a[key][0]==b[key][0]
            w.writerow([seed,key,a[key][0],*a[key][1:],*b[key][1:]])

if __name__=='__main__':
    OUT.mkdir(exist_ok=False)
    with ProcessPoolExecutor(4) as executor:
        list(executor.map(run,range(520,540)))
