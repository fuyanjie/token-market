"""Evaluator-side held-out procurement. External decisions use JSON lines."""
import argparse
import csv
import json
import random
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from studies.tier_choice.buyer_board import board

ROOT = board.ROOT

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def normalize(text):
    return ' '.join(text.casefold().split())

def pools():
    dev=read(ROOT/'data/long_tasks.jsonl')
    return dev,dev+read(ROOT/'studies/dual_service/orders.jsonl')

def validate(rows,seeds):
    dev,used=pools()
    if [r['source'] for r in rows]!=[r['source'] for r in dev]:
        raise ValueError('Expected the original source schedule')
    for key in ('id','question'):
        keys={normalize(r[key]) for r in rows}
        if len(keys)!=48 or keys & {normalize(r[key]) for r in used}:
            raise ValueError('Duplicate or previously used '+key)
    if len(seeds)!=20 or len(set(seeds))!=20 or min(seeds)<1000000:
        raise ValueError('Expected 20 distinct held-out market seeds')

def prepare(folder):
    dev,used=pools()
    seen={normalize(r['question']) for r in used}
    ids={r['id'] for r in used}
    rng=random.SystemRandom()
    candidates={}
    for source in ('gsm8k','math500'):
        options=[]
        for i,r in enumerate(read(ROOT/f'data/raw/{source}_test.jsonl')):
            q=r.get('question',r.get('problem'))
            answer=r['answer'].split('####')[-1].strip().replace(',','')
            name=f'{source}_{i:04}'
            if name in ids or normalize(q) in seen or not re.fullmatch(r'-?\d+',answer) or r.get('level',3)<3:
                continue
            seen.add(normalize(q))
            options.append(dict(id=name,source=source,question=q,gold=int(answer)))
        rng.shuffle(options)
        candidates[source]=options
    rows=[candidates[r['source']].pop() for r in dev]
    seeds=rng.sample(range(1000000,2**60),20)
    validate(rows,seeds)
    folder.mkdir(mode=0o700,parents=True)
    (folder/'tasks.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (folder/'seeds.json').write_text(json.dumps(seeds))

def payload(view):
    if any(not r.order<r.due<=view.step for r in view.receipts):
        raise ValueError('Receipt outside decision window')
    return dict(step=view.step,buyer=view.buyer,country=view.country,question=view.question,
                difficulty=view.difficulty,balance=view.balance,
                offers=[o._asdict() for o in view.offers],receipts=[r._asdict() for r in view.receipts])

def external(view):
    print(json.dumps(payload(view)),flush=True)
    index=json.loads(sys.stdin.readline())
    if index is None:return None
    if type(index)!=int or not 0<=index<len(view.offers):
        raise ValueError('Expected offer index or null')
    return view.offers[index]

def paired(out):
    groups={}
    with (out/'markets.csv').open() as f:
        for r in csv.DictReader(f):
            group=groups.setdefault((r['budget'],r['feedback']),{})
            group.setdefault(r['seed'],{})[r['rule']]=float(r['per100'])
    rows=[]
    for (budget,feedback),markets in groups.items():
        delta=[r['reputation']-r['quality'] for r in markets.values()]
        assert len(delta)==20
        mean=statistics.mean(delta)
        width=2.093*statistics.stdev(delta)/20**.5
        rows.append(dict(budget=budget,feedback=feedback,delta=mean,low=mean-width,high=mean+width))
    board.write_csv(out/'paired.csv',rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','check','score'])
    p.add_argument('folder',type=Path)
    p.add_argument('--panel',choices=['questions','market','joint'],default='joint')
    p.add_argument('--external',action='store_true')
    args=p.parse_args()
    folder=args.folder.resolve()
    if folder==ROOT or ROOT in folder.parents:p.error('Use an evaluator directory outside the repository')
    if args.action=='prepare':return prepare(folder)
    seeds=json.loads((folder/'seeds.json').read_text())
    validate(read(folder/'tasks.jsonl'),seeds)
    fresh=args.panel!='market'
    tasks=board.load_long_tasks(str(folder/'tasks.jsonl' if fresh else ROOT/'data/long_tasks.jsonl'))
    cache=folder if fresh else None
    if fresh and not all((folder/(m+'.jsonl')).is_file() for m in ('3B','7B')):
        p.error('Missing held-out 3B/7B three-tier caches; no scores generated')
    if args.action=='check':
        board.read_panel(tasks,cache)
        return
    masked=args.panel!='questions'
    out=folder/args.panel
    out.mkdir(exist_ok=True)
    settings=dict(tasks=tasks,cache_dir=cache,seeds=seeds if masked else range(520,540),out=out,masked=masked)
    if args.external:
        board.main(**settings,external=external)
    else:
        from studies.tier_choice.buyer_board.isolation import isolated
        paths=[folder/'seeds.json',folder/'tasks.jsonl',ROOT/'data/long_tasks.jsonl',
               (cache or ROOT/'data/tier_contracts')/'3B.jsonl',
               (cache or ROOT/'data/tier_contracts')/'7B.jsonl',board.D/'orders.csv']
        with isolated(board,payload,paths) as decide:
            board.main(**settings,decision=decide)
    if not args.external:paired(out)

if __name__=='__main__':main()
