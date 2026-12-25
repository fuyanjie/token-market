#!/usr/bin/env python3
"""Token Market Research Preview. Python 3.10+, stdlib."""
import argparse
import csv
import json
from pathlib import Path
import runpy
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import evidence
import demo
from dashboard import render

def write_csv(path,rows):
    with path.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def output(p):
    p=p.resolve()
    if p==ROOT or ROOT in p.parents: raise ValueError('choose a new folder outside the package')
    p.mkdir(parents=True,exist_ok=False)
    return p

def load_buyer(path):
    fn=runpy.run_path(str(path))['choose']
    if not callable(fn): raise ValueError('expected choose(view)')
    return fn

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['check','reproduce','evaluate','mix','real','shared','thin','train','train-six','memory','audit-market','all'])
    ap.add_argument('--out',type=Path,help='new directory outside this package')
    ap.add_argument('--buyer',type=Path,help='trusted local Python file defining choose(view)')
    ap.add_argument('--weights',type=Path,help='JSON map of contract probabilities')
    ap.add_argument('--seed',type=int,default=12)
    ap.add_argument('--budget',type=int,default=None)
    ap.add_argument('--stress',action='store_true')
    ap.add_argument('--panel',choices=['dev','tn','ts','to','transfer'],default='transfer')
    ap.add_argument('--workers',type=int,default=2)
    ap.add_argument('--pairs',type=int,default=2)
    ap.add_argument('--seeds',type=int,default=2)
    a=ap.parse_args()
    if a.action in ('real','shared','thin','train','train-six','memory','audit-market','all'):
        if not a.out:ap.error('--out required')
        target=a.out.resolve()
        if target==ROOT or ROOT in target.parents or target.exists():ap.error('use fresh directory outside package')
        if a.stress or a.weights:ap.error('incompatible flags')
        print('Token Market verified',evidence.manifest(),flush=True)
        if a.action=='all':
            import subprocess
            target.mkdir()
            for cmd,extra in [('reproduce',[]),('real',[]),('shared',[]),('thin',[]),('audit-market',[]),('memory',['--workers',str(a.workers)]),('train',['--workers',str(a.workers)]),('train-six',['--workers',str(a.workers)])]:
                subprocess.run([sys.executable,'-I','-B',str(ROOT/'tm.py'),cmd,'--out',str(target/cmd)]+extra,check=True)
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'examples/fixed_intervals.py'),
                            '--base',str(target/'train'),'--six',str(target/'train-six'),
                            '--out',str(target/'paired')],check=True)
            print('Completed all preview tracks', target)
        elif a.action=='train-six':
            import subprocess
            if not 1<=a.workers<=8:ap.error('workers must be 1..8')
            if not sys.platform.startswith('linux'):ap.error('use Python 3.10 on Linux or WSL2')
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'extensions/run.py'),
                            '--out',str(target),'--jobs',str(a.workers)],check=True)
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'examples/check_six.py'),str(target)],check=True)
        elif a.action in ('real','shared','thin'):
            import real
            budget=a.budget if a.budget is not None else (1000 if a.action=='real' else 12000)
            if budget<0:ap.error('negative budget')
            real.evaluate(a.buyer or ROOT/'examples/real_buyer.py',target,a.panel,a.seed,budget,a.action!='real',a.action=='thin')
        elif a.action=='audit-market':
            import represent
            represent.run(target)
        else:
            import batch
            batch.run(ROOT,target,a.workers,a.action,a.pairs,a.seeds)
        return
    if a.budget is None:a.budget=12000
    if a.buyer and a.action!='evaluate': ap.error('--buyer is for evaluate')
    if a.weights and a.action!='mix': ap.error('--weights is for mix')
    if a.action!='evaluate' and (a.seed!=12 or a.budget!=12000 or a.stress):
        ap.error('seed, budget and stress apply to evaluate only')
    if a.action!='check' and not a.out: ap.error('--out is required')
    print('Token Market | files verified:',evidence.manifest())
    if a.action in ('reproduce','check'):
        board,tests=evidence.reproduce()
        print('Aggregate replay | 4400 open tasks | simulated micro-CNY')
        for row in board:
            print('{method:24} {score:7.2%} {fee:9.2f}'.format(**row))
        if a.action=='check': return
        example=ROOT/'examples/buyer.py'
        score,trace=demo.play(load_buyer(example))
        out=output(a.out)
        write_csv(out/'buyers.csv',board)
        write_csv(out/'holm.csv',tests)
        write_csv(out/'example_mix.csv',evidence.portfolio({'G88':.25,'D9':.75}))
        (out/'index.html').write_text(render(board,tests),encoding='utf8')
        print('Report:',out/'index.html')
    elif a.action=='mix':
        weights=json.loads((a.weights or ROOT/'examples/portfolio.json').read_text(encoding='utf8'))
        rows=evidence.portfolio(weights)
        out=output(a.out)
        write_csv(out/'portfolio.csv',rows)
        (out/'weights.json').write_text(json.dumps(weights,sort_keys=True),encoding='utf8')
        print('Fixed mixture | no per-task cap |',rows[-1])
        return
    else:
        example=a.buyer or ROOT/'examples/buyer.py'
        score,trace=demo.play(load_buyer(example),a.seed,a.budget,a.stress)
        out=output(a.out)
    score.update(seed=a.seed,budget=a.budget,stress=a.stress,
                 track='synthetic-practice-v1',buyer_sha256=evidence.hashlib.sha256(example.read_bytes()).hexdigest())
    (out/'practice.json').write_text(json.dumps(score,sort_keys=True,indent=2),encoding='utf8')
    (out/'practice.jsonl').write_text(''.join(json.dumps(t,sort_keys=True)+'\n' for t in trace),encoding='utf8')
    print('Synthetic practice only |',score)
    print('Saved:',out)

if __name__=='__main__':
    try: main()
    except (ValueError,OSError,KeyError,ArithmeticError) as exc: sys.exit(f'Error: {exc}')
