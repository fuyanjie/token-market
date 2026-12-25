"""Full sequential replay with and without the fulfillment multiplier."""
from capacity_sweep import read,key,good
from order_sweep import blind,board,isolated,schedule
import sys,json,statistics,itertools
from collections import Counter
from pathlib import Path

def main(folder):
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    paths=[folder/f for f in ('tasks.jsonl','seeds.json','3B.jsonl','7B.jsonl','joint/orders.csv')]
    tasks=board.load_long_tasks(str(paths[0]))
    root=folder/'warning_sweep'
    counts={};summary=[]
    with isolated(board,blind.payload,paths) as decide:
        for flag,cap,mode in itertools.product(('on','off'),('original','unlimited'),('gsm','mixed')):
            name=cap+'_'+mode
            out=root/(name+'_'+flag)
            out.mkdir(parents=True,exist_ok=True)
            board.main(tasks=tasks,cache_dir=folder,seeds=seeds,out=out,masked=True,decision=decide,
                       seven_tenths=10,schedule=lambda s:schedule(s,mode),unlimited=cap=='unlimited',
                       scheduled_rule='reputation' if flag=='on' else 'quality')
            rows=read(out/'orders.csv')
            old=read(folder/'capacity_sweep'/name/'orders.csv')
            assert len(rows)==len(old)==960
            n=Counter()
            for r,p in zip(rows,old):
                assert key(r)==key(p) and r['step']==p['step'] and int(r['filled'])
                if flag=='on':assert all(r[k]==p[k] for k in r)
                n[int(r['seed'])]+=good(r)
            counts[cap,mode,flag]=n
            summary.append(dict(capacity=cap,sequence=mode,warning=flag,spent=sum(int(r['units']) for r in rows)/400,
                breach=sum(int(r['breach']) for r in rows),good=sum(n.values()),per100=sum(n.values())/9.6,
                service_changes=sum((r['model'],r['cap'])!=(p['model'],p['cap']) for r,p in zip(rows,old))))
    board.write_csv(root/'summary.csv',summary)
    effects=[]
    for cap in ('original','unlimited'):
        gaps={f:[counts[cap,'mixed',f][s]-counts[cap,'gsm',f][s] for s in seeds] for f in ('on','off')}
        gaps['on_minus_off']=[a-b for a,b in zip(gaps['on'],gaps['off'])]
        for flag,v in gaps.items():
            mean=sum(v)/9.6
            w=2.093*statistics.stdev(v)/20**.5*100/48
            effects.append(dict(capacity=cap,warning=flag,total=sum(v),per100=mean,low=mean-w,high=mean+w))
    board.write_csv(root/'effects.csv',effects)

if __name__=='__main__':main(Path(sys.argv[1]).resolve())
