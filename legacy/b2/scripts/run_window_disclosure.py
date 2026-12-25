"""Run the three disclosure windows on paired v7 markets."""
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from run_disclosure import ROOT, tm
from tokenmarket import sim
from tokenmarket.disclosure import QualityDisclosure, WINDOW_MODES

CAP = 4.952408391600001
def run(seed):
    baseline = None
    warm = None
    rows = []
    for mode in WINDOW_MODES:
        scores = {}
        class Observed(QualityDisclosure):
            def choose(self, *args, **kwargs):
                shop = super().choose(*args, **kwargs)
                if shop:
                    scores[self.step] = self.last_score
                return shop
        sim.QualityDisclosure = Observed
        cfg = tm._t5_cfg(tm.load_config(str(ROOT/'configs/v1.0/scale.yaml')), .2, seed)
        cfg['market'].update(quality_disclosure=mode, paired_disclosure_schedule=True)
        cfg['market']['feedback'].update(mode='delayed_sparse',delay_L=1,rule='uniform')
        pool, cache, stats = tm._get_prepared(cfg,str(ROOT/'cache/llm_outputs.jsonl'))
        log = tm._MemLog()
        tm.run_single(cfg,'posted_price','t5_recommender_compliant',seed,
                      tm.build_backends(cfg,{s['backend'] for s in cfg['sellers']},cache),
                      tm.Reputation(cfg['models'],stats),log,pool)
        tasks = [r['task_id'] for r in log.records]
        prefix = [(r['seller_id'],r['correct'],r['feedback_revealed'],r['actual_cost']) for r in log.records[:240]]
        if baseline is not None:
            assert tasks == baseline and prefix == warm
        baseline,warm = tasks,prefix
        spend = 0
        stopped = False
        for step,r in enumerate(log.records):
            bill = r['actual_cost']+r['audit_cost']
            stopped |= spend+bill>CAP
            if not stopped:
                spend+=bill
            if step<240:continue
            served = r['status']=='allowed' and not stopped
            rows.append((seed,mode,step,r['task_id'],r['seller_id'] if served else '',int(served),
                        int(served and r['correct']),int(served and r['correct'] and r['attack_mode']=='none'),
                        scores[step] if served else '',bill if not stopped else 0))
    return rows
if __name__=='__main__':
    with gzip.open('window_orders.csv.gz','wt') as f, ProcessPoolExecutor(4) as pool:
        w=csv.writer(f);w.writerow('seed,mode,step,task,seller,served,correct,clean,score,bill'.split(','))
        for batch in pool.map(run,[*range(800,820),*range(900,920)]):w.writerows(batch)
