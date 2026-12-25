"""Task 3 positive-evidence warnings on task 1's evolving purchase history."""
import csv, inspect, json, sys
from pathlib import Path
import blind
from blind import board
from isolation import isolated
from studies.seller_detection.board import rank

def risk_choice(view,rule):
    if view.step==0:models.clear()
    models.update((o.shop,o.model) for o in view.offers)
    events=[]
    for r in view.receipts:
        assert r.order<r.due<=view.step
        if r.cap<=256:continue
        if r.breach is None:continue
        events.append(dict(kind='identity',shop=r.shop,value=r.breach))
        if r.correct is None:continue
        events.append(dict(kind='correct',shop=r.shop,value=r.correct,
                           prior=rates[r.difficulty,models[r.shop],r.cap]))
    method='combined' if rule=='combined' else 'identity'
    scores=rank(sorted({e['shop'] for e in events}),Counter(),events,0,method)
    alerts=[r['shop'] for r in scores if r['primary']>0 or r['secondary']>0]
    shadow=choose(view,'reputation')
    offers=tuple(o for o in view.offers if o.cap==256 or o.shop not in alerts)
    pick=shadow if rule=='reputation' else choose(view._replace(offers=offers),'reputation')
    return [view.offers.index(o) if o else None for o in (pick,shadow)]+[alerts]

def main(folder):
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    rates={(int(r['difficulty']),r['model'],int(r['tier'])):int(r['success'])/int(r['total'])
           for r in csv.DictReader(open(board.D.parent/'real_rates.csv'))}
    source=f'models={{}}\nrates={rates!r}\n'+inspect.getsource(rank)+'\n'+inspect.getsource(risk_choice)
    paths=[folder/f for f in ('seeds.json','tasks.jsonl','3B.jsonl','7B.jsonl','joint/orders.csv')]
    out=folder/'risk_bridge'
    out.mkdir(exist_ok=True)
    with isolated(board,blind.payload,paths,risk_source=source) as decide:
        board.main(tasks=board.load_long_tasks(str(paths[1])),cache_dir=folder,seeds=seeds,
                   out=out,masked=True,decision=decide,risk_replay=True)
    old=[r for r in csv.DictReader(open(paths[-1])) if r['rule']=='reputation']
    new=[r for r in csv.DictReader(open(out/'orders.csv')) if r['rule']=='reputation']
    assert len(old)==len(new)==3840 and all(a=={k:b[k] for k in a} for a,b in zip(old,new))

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
