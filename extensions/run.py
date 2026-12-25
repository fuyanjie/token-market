"""Refit six restricted V12 R3 comparators, freezing on dev before any transfer scoring."""
import sys,os,json,csv,time,hashlib,argparse,resource,tempfile
from collections import Counter
from pathlib import Path
from multiprocessing import get_context
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[k]='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT)]
import numpy as np
from inputs import (CFG,MENU,ROLES,SPEC,BOOK,LIMITS,IDX,UNIT,CASH,Training,sha,public,audit_structure)
from policies import fit,actions,upfront
import real
from audit import verify, selftest
SEEDS=CFG['seeds']
METHODS=list(CFG['grid'])
D=None
OUT=None
SIG=None
JOBS=None


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    f=path.with_suffix(path.suffix+'.partial'+str(os.getpid()))
    if path.suffix=='.npz':
        with f.open('wb') as h:np.savez_compressed(h,**value)
    elif path.suffix=='.csv':
        with f.open('w',encoding='utf8',newline='') as h:
            wr=csv.DictWriter(h,fieldnames=list(value[0]),lineterminator='\n')
            wr.writeheader()
            wr.writerows(value)
    else:
        f.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
    if path.exists():
        if f.read_bytes()!=path.read_bytes():raise FileExistsError(str(path))
        f.unlink()
    else:
        f.replace(path)


def read(f):return json.loads(f.read_text(encoding='utf-8'))


def signature():
    names=read(HERE/'input_hashes.json')
    for k,v in names.items():
        assert sha(ROOT/k)==v,k
    return hashlib.sha256(json.dumps({f.name:sha(f) for f in sorted(HERE.iterdir())
        if f.suffix in ('.py','.json')},sort_keys=True).encode()).hexdigest()


def label(method,seed,pos):
    return f'{method}_{seed}_{pos}'


def loadmodel(key):
    path=OUT/'fits'/(key+'.npz')
    info=read(path.with_suffix('.json'))
    assert info['signature']==SIG and info['model_sha']==sha(path)
    with np.load(path,allow_pickle=False)as a:return {k:a[k] for k in a.files}


def checkout(model,ix,seed):
    """Batch row-wise public predictions. The signed evaluator handles every purchase."""
    X=public(D,ix)
    rng=np.random.default_rng([seed,923])
    plan,handlers=actions(model,X,rng)
    # Row order / evaluation panel composition must not be inputs.
    probe=np.arange(0,len(X),max(1,len(X)//17))[:17]
    assert np.array_equal(upfront(model,X)[probe],upfront(model,X[probe[::-1]])[::-1])
    records=[]
    for i,initial in zip(ix,plan):
        state=dict(next=-1,keep=0)
        def choose(view):
            assert set(view)=={'x','extra','size','format','menu','balance','remaining'}
            return initial
        def after(view):
            assert set(view['receipt'])=={'features','paid','visible','hold','role','shop'}
            nxt=handlers['after'](view)
            if nxt is not None:
                assert nxt in view['independent']
                state['next']=IDX[nxt]
            return nxt
        def keep(receipts):
            state['keep']=int(handlers['keep'](receipts))
            return bool(state['keep'])
        api=dict(choose=choose)
        if handlers:api.update(after=after,keep=keep)
        res=real.order(D,int(i),api,CASH)
        paid=0;peak=0;hold=0;roles=[]
        for r in res['receipts']:
            a=int(real.D(r['paid'])*UNIT)
            h=int(real.D(r['hold'])*UNIT)
            peak=max(peak,paid+h)
            paid+=a;hold+=h
            assert 0<a<=h
            roles.append(ROLES.index(r['role']))
        assert res['calls']==len(roles)<=3 and peak<=CASH and res['paid']==paid and not res['rejected']
        records.append([int(i),IDX.get(initial,-1),state['next'],state['keep'],res['correct'],
                        paid,res['calls'],res['done'],peak,hold,*roles,*([-1]*(3-len(roles)))])
    return np.array(records,dtype=np.int64)


def summary(r):
    return dict(n=int(len(r)),correct=int(r[:,4].sum()),bills=int(r[:,6].sum()),
                amount=int(r[:,5].sum())/UNIT,done=int(r[:,7].sum()))


def devfit(args):
    method,seed,k=args
    curr=label(*args)
    dest=OUT/'fits'/(curr+'.npz')
    if dest.with_suffix('.json').exists():
        loadmodel(curr)
        return curr
    start=time.process_time()
    tr=Training(D)
    model,audit=fit(method,CFG['grid'][method][k],seed,tr,MENU,BOOK,LIMITS)
    assert all(np.isfinite(v).all() for v in model.values() if v.dtype.kind in 'if')
    if tr.trajectory is not None:
        write(OUT/'streams'/(curr+'.npz'),dict(stream=tr.trajectory))
    write(dest,model)
    dev=checkout(model,np.flatnonzero(D['p']==1),seed)
    comp=summary(dev)
    write(OUT/'dev'/(curr+'.npz'),dict(ledger=dev))
    write(dest.with_suffix('.json'),dict(signature=SIG,method=method,seed=seed,grid=k,
          param=CFG['grid'][method][k],audit=audit,model_sha=sha(dest),dev=comp,
          dev_sha=sha(OUT/'dev'/(curr+'.npz')),cpu=time.process_time()-start))
    return curr


def evalone(args):
    method,seed,k=args
    key=label(*args)
    out=OUT/'held'/(key+'.npz')
    if out.with_suffix('.json').exists():
        rec=read(out.with_suffix('.json'))
        assert rec['sha']==sha(out) and rec['signature']==SIG and rec['freeze']==sha(OUT/'freeze.json')
        return key
    model=loadmodel(key)
    assert str(model['method'])==method and float(model['param'])==CFG['grid'][method][k]
    start=time.process_time()
    ar=checkout(model,np.flatnonzero(D['p']>=3),seed)
    write(out,dict(ledger=ar))
    write(out.with_suffix('.json'),dict(key=key,sha=sha(out),signature=SIG,freeze=sha(OUT/'freeze.json'),
                                      result=summary(ar),cpu=time.process_time()-start))
    return key


def runpool(fn,args):
    n=min(JOBS,len(args))
    with get_context('fork').Pool(n)as pool:
        for i,key in enumerate(pool.imap_unordered(fn,args,chunksize=1)):
            if (i+1)%5==0 or i+1==len(args):print(fn.__name__,i+1,'/',len(args),key,flush=True)


def freeze():
    rows=[]
    selected={}
    frozen_models={}
    for method in METHODS:
        trials=[]
        for k,val in enumerate(CFG['grid'][method]):
            group=[]
            for seed in SEEDS:
                key=label(method,seed,k)
                f=OUT/'fits'/(key+'.json')
                d=read(f)
                assert d['signature']==SIG and d['dev']['n']==1200 and d['grid']==k
                assert sha(f.with_suffix('.npz'))==d['model_sha'] and sha(OUT/'dev'/(key+'.npz'))==d['dev_sha']
                frozen_models[key]=d['model_sha']
                group.append(d['dev'])
            n=sum(q['n'] for q in group)
            value=sum(q['correct']for q in group)/n
            fee=sum(q['amount']for q in group)/n
            utility=value-CFG['dev_penalty']*fee/CFG['cash']
            trials.append((utility,-fee,-k))
            rows.append(dict(method=method,grid=k,param=val,dev_tasks=1200,seeds=len(SEEDS),
                             accuracy=value,fee=fee,objective=utility))
        selected[method]=-max(trials)[2]
    for r in rows:r['selected']=int(r['grid']==selected[r['method']])
    write(OUT/'tables/dev_selection.csv',rows)
    write(OUT/'freeze.json',dict(selected=selected,signature=SIG,
        protocol=sha(HERE/'protocol.json'),models=frozen_models,choices=sha(OUT/'tables/dev_selection.csv')))
    print('Frozen dev choices',selected,sha(OUT/'freeze.json'),flush=True)


def main():
    global D,OUT,JOBS,SIG
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--stage',choices=['inspect','pilot','develop','freeze','evaluate','audit','all'],default='all')
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    OUT=a.out.resolve()
    if not __debug__ or OUT==ROOT or ROOT in OUT.parents or not 1<=a.jobs<=32:
        p.error('Use an external directory, normal Python checks and 1–32 workers.')
    JOBS=a.jobs
    OUT.mkdir(parents=True,exist_ok=True)
    import fcntl
    lock=(OUT/'fit.lock').open('ab')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    SIG=signature()
    D=real.data()
    for v in D.values():v.flags.writeable=False
    stages=['inspect','pilot','develop','freeze','evaluate','audit'] if a.stage=='all' else [a.stage]
    for stage in stages:
        if stage=='inspect':
            write(OUT/'checked.json',dict(signature=SIG,protocol=sha(HERE/'protocol.json'),scope=audit_structure(D)))
            print('Inventory',read(OUT/'checked.json'),flush=True)
            continue
        assert read(OUT/'checked.json')['signature']==SIG
        if stage=='pilot':
            selftest(D)
            runpool(devfit,[(m,SEEDS[0],1)for m in METHODS])
            write(OUT/'pilot.json',dict(signature=SIG,methods=METHODS,seed=SEEDS[0]))
        if stage=='develop':
            assert read(OUT/'pilot.json')['signature']==SIG
            runpool(devfit,[(m,sd,i)for m in METHODS for sd in SEEDS for i in range(3)])
            write(OUT/'develop.json',dict(signature=SIG,fit_count=90))
        if stage=='freeze':
            assert read(OUT/'develop.json')['signature']==SIG
            freeze()
        if stage in ('evaluate','audit'):
            block=read(OUT/'freeze.json')
            assert block['signature']==SIG and block['choices']==sha(OUT/'tables/dev_selection.csv')
            held=[(m,sd,block['selected'][m]) for m in METHODS for sd in SEEDS]
            for args in held:
                k=label(*args)
                assert block['models'][k]==sha(OUT/'fits'/(k+'.npz'))
            if stage=='evaluate':
                runpool(evalone,held)
            else:
                verify(D,OUT,block)
        print('OK',stage,flush=True)


if __name__=='__main__':
    main()
