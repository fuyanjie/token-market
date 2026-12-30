#!/usr/bin/env python3
# 命令行入口与评测任务选择
"""Token Market | Offline buyer benchmark"""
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
    fn=runpy.run_path(str(path)).get('choose')
    if not callable(fn): raise ValueError('expected choose(view)')
    return fn

def options(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cmd = ap.add_subparsers(dest='action', required=True)
    descriptions = {
        'check': 'verify files and replay aggregate scores with the standard library',
        'validate': 'reconcile public arrays, contracts, splits and intervention blocks',
        'reproduce': 'write the bilingual dashboard, tables, and a practice trace',
        'real': 'score a buyer on recorded task features under an independent cash cap',
        'compare': 'audit fixed-service order logs and compare on the open panel',
        'shared': 'six-seat buyer replay with compliant sellers',
        'thin': 'six-seat buyer replay with restricted supply',
        'audit-market': 'check archived wallet and eight-pass intervention summaries',
        'train': 'refit the original fixed-service controllers on Linux',
        'train-six': 'refit the six additional restricted adaptations on Linux',
        'memory': 'refit eight-pass intervention pairs on Linux',
        'all': 'run the public refit and replay pipeline on Linux',
        'mix': 'compute an uncapped, task-independent contract mixture',
        'evaluate': 'test the synthetic practice buyer interface',
    }
    for name, help_text in descriptions.items():
        p = cmd.add_parser(name, help=help_text, description=help_text, allow_abbrev=False)
        if name not in ('check', 'validate'):
            p.add_argument('--out', type=Path, required=True, help='new directory outside this package')
        if name in ('real','shared','thin','evaluate'):
            p.add_argument('--buyer',type=Path,help='trusted Python file defining choose(view)')
            p.add_argument('--seed',type=int,default=12,help='task-order seed (default 12)')
            p.add_argument('--budget',type=int,default=1000 if name=='real' else 12000,
                           help='simulated micro-CNY per task for real, per wallet otherwise')
        if name in ('real','shared','thin'):
            p.add_argument('--panel',choices=['dev','tn','ts','to','transfer'],default='transfer')
        if name=='compare':
            p.add_argument('--buyer',type=Path,help='optional: execute this trusted original buyer to verify deterministic replay')
            p.add_argument('--run',type=Path,required=True,help='completed real transfer run')
        if name=='evaluate':
            p.add_argument('--stress',action='store_true')
        if name=='mix':
            p.add_argument('--weights',type=Path,help='JSON map of contract probabilities')
        if name in ('train','train-six','all','memory'):
            p.add_argument('--workers',type=int,default=2,help='parallel workers, 1 to 8')
        if name=='memory':
            p.add_argument('--pairs',type=int,default=2,help='number of replacements, 1 to 800')
            p.add_argument('--seeds',type=int,default=2,help='number of paired seeds, 1 to 5')
    a = ap.parse_args(argv)
    if getattr(a,'budget',0)<0:
        ap.error('budget must be nonnegative')
    for arg,maximum in [('workers',8),('pairs',800),('seeds',5)]:
        if not 1<=getattr(a,arg,1)<=maximum:
            ap.error(f'--{arg} must be 1..{maximum}')
    if getattr(a,'out',None):
        path=a.out.resolve()
        if a.out.is_symlink() or path==ROOT or ROOT in path.parents or path.exists():
            ap.error('use a fresh directory outside this package')
    if getattr(a,'buyer',None) and not a.buyer.is_file():
        ap.error('buyer file not found')
    if a.action in ('all','train','train-six','memory'):
        if not sys.platform.startswith('linux'):
            ap.error('controller fitting needs Linux x86-64 or WSL on x86-64. See requirements.txt')
        if not __debug__:
            ap.error('refitting requires assertions. Remove -O and -OO')
        import numpy, scipy
    if a.action=='reproduce':
        a.seed, a.budget, a.stress = 12,12000,False
    return a


def main():
    a=options()
    print('Token Market | files verified:',evidence.manifest(),flush=True)
    if a.action=='validate':
        import validation
        validation.run()
        return
    if a.action=='compare':
        import scorecard
        scorecard.run(a.run.resolve(), a.out.resolve(), a.buyer)
        return
    if a.action in ('real','shared','thin','train','train-six','memory','audit-market','all'):
        target=a.out.resolve()
        if a.action=='all':
            import subprocess
            target.mkdir(parents=True)
            for cmd,extra in [('reproduce',[]),('real',[]),('shared',[]),('thin',[]),('audit-market',[]),('memory',['--workers',str(a.workers)]),('train',['--workers',str(a.workers)]),('train-six',['--workers',str(a.workers)])]:
                subprocess.run([sys.executable,'-I','-B',str(ROOT/'tm.py'),cmd,'--out',str(target/cmd)]+extra,check=True)
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'examples/fixed_intervals.py'),
                            '--base',str(target/'train'),'--six',str(target/'train-six'),
                            '--out',str(target/'paired')],check=True)
            print('Completed public replay and refit pipeline', target)
        elif a.action=='train-six':
            import subprocess
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'extensions/run.py'),
                            '--out',str(target),'--jobs',str(a.workers)],check=True)
            subprocess.run([sys.executable,'-I','-B',str(ROOT/'examples/check_six.py'),str(target)],check=True)
        elif a.action in ('real','shared','thin'):
            import real
            real.evaluate(a.buyer or ROOT/'examples/real_buyer.py',target,a.panel,a.seed,a.budget,a.action!='real',a.action=='thin')
        elif a.action=='audit-market':
            import represent
            represent.run(target)
        else:
            import batch
            batch.run(ROOT,target,a.workers,a.action,getattr(a,'pairs',2),getattr(a,'seeds',2))
        return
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
                 track='synthetic-practice',buyer_sha256=evidence.hashlib.sha256(example.read_bytes()).hexdigest())
    (out/'practice.json').write_text(json.dumps(score,sort_keys=True,indent=2),encoding='utf8')
    (out/'practice.jsonl').write_text(''.join(json.dumps(t,sort_keys=True)+'\n' for t in trace),encoding='utf8')
    print('Synthetic practice only |',score)
    print('Saved:',out)

if __name__=='__main__':
    try: main()
    except ModuleNotFoundError as exc: sys.exit(f'Missing dependency: {exc.name}. See requirements.txt')
    except (ValueError,OSError,KeyError,ArithmeticError) as exc: sys.exit(f'Error: {exc}')
