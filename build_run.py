"""Start with an empty work directory. No packages, privileged operation or network required."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def prepare(dest,ten,source,fan):
    if dest.exists() or dest.is_relative_to(ROOT) or dest==ROOT:
        raise ValueError('Use a new directory outside the release tree')
    if source and fan: raise ValueError('Choose one data source')
    dest.mkdir(parents=True,mode=0o700)
    for section in ('market82','judge'):
        shutil.copytree(ROOT/section,dest/section,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for k in ('interop.py','audit_run.py','train_demo.py','synthetic.py','score_local.py','evaluation.py'):
        shutil.copy2(ROOT/k,dest/k)
    data=dest/'market82/data'
    mode='synthetic'
    if source:
        mode='local-numeric'
        if (source/'synthetic.json').exists(): raise ValueError('Use the synthetic builder for fixtures')
        prefix='' if ten else 'pilot_'
        for name in ('train.jsonl.gz','dev-main.jsonl.gz','train_only_clusters.csv',prefix+'runtime.json',prefix+'batch.json'):
            f=source/name
            if f.is_symlink() or not f.is_file():raise ValueError('Missing ordinary file '+name)
            shutil.copyfile(f,data/name)
        if digest(data/'train.jsonl.gz')==digest(data/'dev-main.jsonl.gz'):raise ValueError('Identical splits')
    else:
        from synthetic import generate
        generate(data,ten)
        if fan:
            from market82.dataio import read_deck,save_deck
            info=json.loads((fan/'origin.json').read_text())
            if info['models']!=(10 if ten else 4):raise ValueError('service mismatch')
            mode='hybrid-'+info['mode']
            for name in ('train.jsonl.gz','dev-main.jsonl.gz'):
                other=read_deck(fan/name)
                if len(other)!=24 or any(x['task']['kind']!='fan' for x in other):raise ValueError(name)
                other_iter=iter(other)
                save_deck([next(other_iter) if c['task']['kind']=='fan' else c for c in read_deck(data/name)],data/name)
    if source:
        from market82.dataio import read_deck
        for name in ('train.jsonl.gz','dev-main.jsonl.gz'):
            if any(z.get('origin')=='synthetic' for c in read_deck(data/name) for n in c['nodes'] for v in n['records'].values() for z in v.values()):
                raise ValueError('Synthetic reply in numeric import')
    (data/'run.json').write_text(json.dumps(dict(mode=mode,services=10 if ten else 4,official=False)))
    return data

def train(dest,ten,full):
    def call(*args):
        print('+',*args,flush=True)
        subprocess.run([sys.executable,'-B','-S',*args],cwd=dest,check=True)
    data=dest/'market82/data'
    call('-c','from market82.datacard import *; root=DEFAULT.parent; (root/"profile.json").write_text(json.dumps(describe(root,"'+('b2' if ten else 'pilot')+'"),indent=2))')
    call('-m','market82.datacard','--check')
    call('-m','market82','train','weights')
    for name in ['policy.json','invoice.json']:shutil.copyfile(dest/'weights'/name,data/name)
    if full:
        call('-m','market82.calibrate','--output','market82/data/calibration.json')
        call('-m','market82.learn','--output','rollout-training','--blocks','4','--jobs','1')
        shutil.copyfile(dest/'rollout-training/rollout.json',data/'rollout.json')
    else:
        call('train_demo.py')
    call('-m','market82','init','starter','--weights','weights/policy.json')
    call('-m','market82.standalone','adaptive','external')
    files=sorted([p for k in ['market82','judge'] for p in (dest/k).rglob('*') if p.is_file()]+[dest/'interop.py',dest/'score_local.py'])
    (dest/'SHA256SUMS').write_text(''.join(digest(p)+'  '+p.relative_to(dest).as_posix()+'\n' for p in files))
    call('-m','market82','play','--buyer','starter','--market','E','--statement','paid.jsonl','--trace','views.jsonl')
    call('interop.py','--mode','smoke','--output','match.json','adaptive')
    return call

if __name__=='__main__':
    if not __debug__ or sys.version_info<(3,10):raise SystemExit('Use Python 3.10+ without -O')
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest',type=Path)
    parser.add_argument('--ten',action='store_true')
    parser.add_argument('--full-fit',action='store_true')
    parser.add_argument('--numeric',type=Path,help='Trusted locally compiled training and development profiles')
    parser.add_argument('--fan',type=Path,help='Local FanOutQA extension')
    parser.add_argument('--skip-board',action='store_true')
    a=parser.parse_args()
    dest=a.dest.resolve()
    data=prepare(dest,a.ten,a.numeric,a.fan)
    print('Local exercise only', (data/'run.json').read_text(), flush=True)
    call=train(dest,a.ten,a.full_fit)
    if not a.skip_board:call('score_local.py','external','--output','board','--expect-match')
    call('audit_run.py')
    print('Completed local exercise',dest)
