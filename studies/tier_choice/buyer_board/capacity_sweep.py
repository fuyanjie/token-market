"""Frozen orders, paired capacity settings and a non-mutating warning probe."""
from order_sweep import *
from collections import Counter
import statistics

def read(p):return list(csv.DictReader(open(p)))
def key(r):return (r['seed'],r['buyer'],r['item'])
def good(r):return int(r['correct'])*(1-int(r['breach']))
def main(folder):
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    paths=[folder/f for f in ('tasks.jsonl','seeds.json','3B.jsonl','7B.jsonl','joint/orders.csv')]
    tasks=board.load_long_tasks(str(paths[0]))
    root=folder/'capacity_sweep'
    panels={};summary=[]
    with isolated(board,blind.payload,paths) as decide:
        for cap in ('original','unlimited'):
            for mode in ('gsm','mixed'):
                out=root/(cap+'_'+mode)
                out.mkdir(parents=True,exist_ok=True)
                board.main(tasks=tasks,cache_dir=folder,seeds=seeds,out=out,masked=True,decision=decide,
                           seven_tenths=10,schedule=lambda s:schedule(s,mode),unlimited=cap=='unlimited',warning_probe=True)
                rows=read(out/'orders.csv')
                prior=read(folder/'order_sweep'/f'{mode}_10/orders.csv')
                assert len(rows)==len(prior)==960 and all(int(r['filled']) for r in rows)
                if cap=='original':assert all(a=={k:b[k] for k in a} for a,b in zip(prior,rows))
                assert all(key(a)==key(b) and a['step']==b['step'] for a,b in zip(prior,rows))
                panels[cap,mode]={key(r):r for r in rows}
                total=lambda k:sum(int(r[k]) for r in rows)
                summary.append(dict(capacity=cap,order=mode,spent=total('units')/400,breach=total('breach'),
                    good=sum(map(good,rows)),changed=sum(r['shop']!=r['neutral_shop'] for r in rows),
                    avoided=total('neutral_bad')-total('breach'),local_gain=sum(map(good,rows))-total('neutral_good')))
    board.write_csv(root/'summary.csv',summary)
    pairs=[];effects={}
    for cap in ('original','unlimited'):
        a,b=[panels[cap,m] for m in ('gsm','mixed')]
        diff=Counter()
        for k,x in a.items():
            y=b[k]
            gain=good(y)-good(x)
            diff[k[0]]+=gain
            pairs.append(dict(capacity=cap,seed=k[0],buyer=k[1],item=k[2],original=x['shop'],mixed=y['shop'],
                warned=int(x['shop'] in y['warnings'].split()),neutral_returns=int(y['neutral_shop']==x['shop']),
                delta=gain,neutral_delta=int(y['neutral_good'])-int(x['neutral_good'])))
        effects[cap]=diff
    board.write_csv(root/'pairs.csv',pairs)
    effects['interaction']={s:effects['unlimited'][s]-effects['original'][s] for s in diff}
    for name,v in effects.items():
        w=2.093*statistics.stdev(v.values())*20**.5
        print(name,sum(v.values()),w)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
