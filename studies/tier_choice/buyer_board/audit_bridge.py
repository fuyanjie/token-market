"""Allocate fixed audit slots from public order metadata and delivered receipts."""
from pathlib import Path
from collections import Counter
import csv, inspect, json, sys
from risk_bridge import blind,board,rank,risk_choice,isolated

def select(queue,visible,model,rates,rule,step):
    counts=Counter()
    residual=Counter()
    known=set()
    for r in visible:
        assert r.order<r.due<=step
        counts[r.shop]+=1
        residual[r.shop]+=rates[r.difficulty,model[r.shop],r.cap]-r.correct
        if r.breach:known.add(r.shop)
    def score(i):
        s,k,_=queue[i]
        if rule!='priority' or k==256 or s in known:return 0
        return max(0,residual[s]/(5+counts[s]))
    pick=max(queue,key=lambda i:(score(i),i))
    return pick,score(pick)

def select_wrong(queue,visible,model,rates,rule,step):
    assert all(r.order<r.due<=step for r in visible)
    wrong={r.order for r in visible if r.correct==0}
    known={r.shop for r in visible if r.breach==1}
    def priority(i):
        shop,cap,_=queue[i]
        return int(rule=='priority' and i in wrong and cap>256 and shop not in known)
    pick=max(queue,key=lambda i:(priority(i),i))
    return pick,priority(pick)

def main(folder,split=False):
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    rates={(int(r['difficulty']),r['model'],int(r['tier'])):int(r['success'])/int(r['total'])
           for r in csv.DictReader(open(board.D.parent/'real_rates.csv'))}
    source=f'models={{}}\nrates={rates!r}\n'+inspect.getsource(rank)+'\n'+inspect.getsource(risk_choice)
    paths=[folder/f for f in ('seeds.json','tasks.jsonl','3B.jsonl','7B.jsonl','risk_bridge/orders.csv')]
    out=folder/('split_bridge' if split else 'audit_bridge')
    out.mkdir(exist_ok=True)
    with isolated(board,blind.payload,paths,risk_source=source) as decide:
        board.main(tasks=board.load_long_tasks(str(paths[1])),cache_dir=folder,seeds=seeds,
                   out=out,masked=True,decision=decide,risk_replay=True,audit_selector=select_wrong if split else select,split=split)
    if split:return
    old=[r for r in csv.DictReader(open(paths[-1])) if r['rule']=='confirmed']
    new=[r for r in csv.DictReader(open(out/'orders.csv')) if r['rule']=='confirmed']
    assert len(old)==len(new)==3840 and all(a=={k:b[k] for k in a} for a,b in zip(old,new))

if __name__=='__main__':main(Path(sys.argv[1]).resolve(),'--split' in sys.argv)
