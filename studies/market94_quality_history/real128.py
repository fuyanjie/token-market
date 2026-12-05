"""Paired short-task replay, with a separate evaluator-only tier ledger."""
from fee_quote import prepare_panel, panel, ROOT, HERE
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv

def run(seed):
    old, pool, backends, settings = prepare_panel()
    new = panel.materialize(panel.load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    new['model_type_history'] = old['model_type_history']
    targets = {s['id'] for s in new['sellers'] if s.get('contract_type')=='tier'}
    assert len(targets)==9 and len(new['sellers'])==94
    import copy
    approx=copy.deepcopy(new)
    approx['market'].pop('short_tier_cache')
    summary, ledger = [], []
    for mode,cfg in [('legacy',old),('tier',approx),('real',new)]:
        cfg['seller_contracts']['quote_input_fee']=True
        hits=Counter()
        def record(i,r,good):
            if r['seller_id'] not in targets or r['status']!='allowed':return
            hit=r['attack_mode']=='downgrade'
            hits['orders']+=1
            hits['attacks']+=hit
            if mode!='legacy':
                cap=128 if hit else 256
                assert r['actual_model']==r['claimed_model'] and r['actual_tokens']<=cap
                assert not (hit and good)
                ledger.append(dict(mode=mode,difficulty=r["difficulty"],prob=r["downgrade_prob"],seed=seed,step=i,shop=r['seller_id'],task=r['task_id'],
                    model=r['actual_model'],ordered=256,actual=cap,tokens=r['actual_tokens'],
                    correct=r['correct'],qualified=good))
        _,v=panel.evaluate(cfg,pool,backends,seed,'risk',1.,settings,True,record)
        summary.append(dict(seed=seed,mode=mode,filled=v['filled'],good=v['qualified'],
            spent=v['purchase']+v['verification_fee'],target_orders=hits['orders'],hits=hits['attacks']))
    return summary,ledger

if __name__=='__main__':
    with ProcessPoolExecutor(8) as ex:
        results=list(ex.map(run,range(520,540)))
    for i,name in enumerate(('real128','real128_orders')):
        rows=[r for pair in results for r in pair[i]]
        with open(HERE/(name+'.csv'),'w') as f:
            w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
