"""Measure the gain from downgrading each E1 target order before and after expected audit losses."""
from run import *
from types import SimpleNamespace
from tokenmarket.gateway import CrossBorderGateway
from tokenmarket.compliance import ComplianceEngine
from tokenmarket.sellers import load_sellers
LOCK.update(json.loads((OUT/"calibration.json").read_text()))
header=json.loads((OUT/"schema.json").read_text())
margins=[]
for seed in TEST:
    cfg=cfg_for(seed); buyers=load_buyers(cfg)
    tasks=sample_run_tasks(PK,buyers,480,seed)
    by_id={s.id:s for s in load_sellers(cfg)}
    buyer_map={b.id:b for b in buyers}
    gw=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
    for line in gzip.open(OUT/f'orders_{seed}.jsonl.gz','rt'):
        fields=json.loads(line)
        if fields[0]!='E1_B':continue
        r=dict(zip(header,fields))
        if not r['target']: continue
        i=int(r['task_id'][1:5]);task=tasks[i];s=by_id[r['seller_id']]
        buyer=buyer_map[task.buyer_id]
        fee=gw.corridor_params(buyer.jurisdiction,s.jurisdiction)[1]
        cap=LOCK['cap95'][str(task.difficulty)]
        vals=[]
        for model,cost in [(s.claimed_model,s.honest_cost_per_1k),(s.actual_model,s.cost_per_1k)]:
            a=LOCK['profiles'][model][str(task.difficulty)]
            revenue=sum(w*min(cap/(1+fee),s.price_per_1k*n/1000) for n,w in a['lengths'])
            vals.append(revenue-cost*a['tokens']/1000)
        margins.append(vals[1]-vals[0])
print('gross downgrade gain',min(margins),max(margins),'positive',sum(x>0 for x in margins),'expected fine',LOCK['penalty_expect'])
