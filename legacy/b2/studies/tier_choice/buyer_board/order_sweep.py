"""Paired source ordering with fixed buyer assignments and within-source order."""
import csv,json,random,sys
from pathlib import Path
import blind
from blind import board
from isolation import isolated

def schedule(seed,mode):
    turns=[j%6 for j in range(48)]
    if mode=='math':
        for i in (18,19):turns[i],turns[i+4]=turns[i+4],turns[i]
    queues={}
    for buyer in range(6):
        ids=list(range(buyer,48,6))
        labels=[i>=28 for i in ids]
        if mode=='math':labels.reverse()
        if mode=='mixed':random.Random(f'order-{seed}-{buyer}').shuffle(labels)
        pools={v:iter([i for i in ids if (i>=28)==v]) for v in (True,False)}
        queues[buyer]=iter([next(pools[v]) for v in labels])
    seq=[next(queues[b]) for b in turns]
    assert sorted(seq)==list(range(48))
    assert mode!='math' or all(i>=28 for i in seq[:20])
    return seq

def main(folder):
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    paths=[folder/f for f in ('tasks.jsonl','seeds.json','3B.jsonl','7B.jsonl','joint/orders.csv')]
    tasks=board.load_long_tasks(str(paths[0]))
    assert [t.difficulty for t in tasks]==[4]*28+[5]*20
    with isolated(board,blind.payload,paths) as decide:
        for mode in ('gsm','math','mixed'):
            for ratio in (11,10):
                out=folder/'order_sweep'/f'{mode}_{ratio}'
                out.mkdir(parents=True,exist_ok=True)
                board.main(tasks=tasks,cache_dir=folder,seeds=seeds,out=out,masked=True,decision=decide,
                           seven_tenths=ratio,schedule=lambda s:schedule(s,mode))
                if mode=='gsm':
                    orig=folder/'price_sweep'/str(ratio)/'orders.csv'
                    prev=[r for r in csv.DictReader(open(orig)) if
                          (r['budget'],r['feedback'],r['rule'])==('wide','sparse','reputation')]
                    assert prev==list(csv.DictReader(open(out/'orders.csv')))

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
