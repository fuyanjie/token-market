"""Summarize two sets of frozen V12 R3 predictions. No fitting or inference.
Use only outputs of retrain/score.py and extensions/run.py from this release.
"""
import argparse,csv,hashlib,json,os,sys
from pathlib import Path
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[k]='1'
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SEEDS=tuple(range(77135,77140))
LABELS={'Cascade':'Cascade Routing','Econ90':'Dynamic'}
BASE=('Direct','Plan','Fixed','Repeat','Cascade','MasRouter','CARL','Solo','Econ90')
EXTRA=('BEST-Route','CAP','UniScale','Select-Then-Decompose','CLEAR','PILOT')
N=4400
REPS=10000
RNG=122512
UNIT=10**9


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding='utf8',newline='')as f:
        return list(csv.DictReader(f))


def save(p,rows):
    with p.open('x',encoding='utf8',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def load_data(pkg):
    d={}
    for k in ('context','engine','usage'):
        with np.load(pkg/'open'/(k+'.npz'),allow_pickle=False) as z:
            d.update({name:z[name] for name in ('p','g','wide','y') if name in z})
    assert np.bincount(d['p']).tolist()==[8000,1200,800,2000,1200,1200]
    assert len(set(d['g']))==3600
    ix=np.flatnonzero(d['p']>=3)
    parts=d['p'][ix]
    masks={'all':np.ones(len(ix),bool),'tn':parts==3,'ts':parts==4,'to':parts==5,
           'weak_clean':~np.isin(d['wide'][ix],d['wide'][d['p']<3])}
    assert masks['weak_clean'].sum()==4324
    return d,ix,masks


def original(file,ix,require_index):
    with np.load(file,allow_pickle=False) as a:
        if require_index or 'index' in a.files:
            assert np.array_equal(a['index'],ix)
        available=a['names'].tolist()
        select=[available.index(k) for k in BASE]
        block=np.stack([a[k][select] for k in ('y','fee','calls','done','peak')],axis=2)
    return {LABELS.get(name,name):b for name,b in zip(BASE,block)}


def additional(trial,ix,frozen,seed):
    out={}
    for method in EXTRA:
        key=f"{method}_{seed}_{frozen['selected'][method]}"
        p=trial/'held'/(key+'.npz')
        rec=json.loads(p.with_suffix('.json').read_text(encoding='utf8'))
        assert rec['freeze']==sha(trial/'freeze.json') and rec['sha']==sha(p)
        with np.load(p,allow_pickle=False) as a:r=a['ledger']
        assert np.array_equal(r[:,0],ix)
        out[method]=np.column_stack([r[:,4],r[:,5]/UNIT,r[:,6],r[:,7],r[:,8]/UNIT])
    return out


def summarize(pkg,trial,base_files,require_index=False):
    d,ix,masks=load_data(pkg)
    frozen=json.loads((trial/'freeze.json').read_text(encoding='utf8'))
    assert json.loads((trial/'verified.json').read_text())['freeze']==sha(trial/'freeze.json')
    identity={r['method']:j for j,r in enumerate(read(pkg/'data/fixed_service.csv'))}
    assert len(identity)==15
    summary=[]
    records=[]
    for seed in SEEDS:
        snap=original(base_files[seed],ix,require_index)
        snap.update(additional(trial,ix,frozen,seed))
        assert snap.keys()==identity.keys()
        records.append(np.stack([snap[k] for k in identity]))
        assert np.array_equal(snap['Direct'][:,0],d['y'][ix,8])
        for k in identity:
            r=snap[k]
            assert r.shape==(N,5) and np.isfinite(r).all()
            assert np.isin(r[:,[0,3]],[0,1]).all() and (r[:,0]<=r[:,3]).all()
            assert (r[:,3]<=r[:,2]).all() and np.isin(r[:,2],[0,1,2,3]).all()
            assert (r[:,1]>=0).all() and (r[:,1]<=r[:,4]+1e-7).all() and r[:,4].max()<=1000+1e-7
            for panel,mask in masks.items():
                f=r[mask]
                summary.append(dict(method=k,seed=seed,panel=panel,n=len(f),clusters=len(set(d['g'][ix][mask])),
                    wide=len(set(d['wide'][ix][mask])),correct=int(f[:,0].sum()),amount=float(f[:,1].sum()),
                    bills=int(f[:,2].sum()),done=int(f[:,3].sum()),max_cash=float(f[:,4].max())))
    data=np.stack(records)
    names=list(identity)
    for saved in read(pkg/'data/fixed_service.csv'):
        a=data[:,identity[saved['method']]]
        mean=a.mean(axis=(0,1))
        for i,name in enumerate(('score','fee','calls','done')):
            assert np.isclose(mean[i],float(saved[name]),atol=1e-8,rtol=0),(name,mean[i],saved)
    return summary,data,names,d['p'][ix],d['g'][ix]


def bootstrap(data,names,parts,groups):
    """Independent core-cluster resampling within each split, crossed with seed resampling.
    One draw is shared by every policy. No attempt to correct for selecting the display set.
    """
    rng=np.random.default_rng(RNG)
    assert data.shape==(5,15,N,5)
    batches=[]
    for label,num in ((3,500),(4,300),(5,300)):
        k=np.flatnonzero(parts==label)
        k=k[np.argsort(groups[k],kind='stable')].reshape(num,4)
        assert len(np.unique(groups[k]))==num and (groups[k]==groups[k[:,0],None]).all()
        x=data[:,:,k,:2].sum(axis=3).transpose(2,0,1,3).reshape(num,-1)
        batches.append(x)
    assert len(set(groups))==1100
    replicates=[]
    for i in range(0,REPS,200):
        b=min(REPS-i,200)
        tot=0.
        for a in batches:
            n=len(a)
            counts=rng.multinomial(n,np.full(n,1/n),size=b)
            tot+=counts@a
        freq=rng.multinomial(5,[.2]*5,size=b)
        pred=np.einsum('bj,bjkl->bkl',freq,tot.reshape(b,5,15,2))/(5*N)
        replicates.append(pred)
    draws=np.concatenate(replicates)
    base=names.index('Solo')
    means=data[:,:,:,:2].mean(axis=(0,2))
    result=[]
    for j,k in enumerate(names):
        row=dict(method=k,n=N,core_groups=1100,seeds=5,resamples=REPS)
        for label,axis,relative in (('accuracy_pct',0,False),('fee',1,False),
                                     ('vs_solo_pp',0,True),('vs_solo_fee',1,True)):
            unit=1 if axis else 100
            mu=means[j,axis]-(means[base,axis] if relative else 0)
            vals=draws[:,j,axis]-(draws[:,base,axis] if relative else 0)
            lo,hi=np.quantile(vals*unit,[.025,.975])
            row[label]=round(mu*unit,8)
            row[label+'_lo']=round(float(lo),8)
            row[label+'_hi']=round(float(hi),8)
        result.append(row)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base',type=Path,required=True)
    ap.add_argument('--six',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    arg=ap.parse_args()
    if not __debug__ or ROOT in arg.out.resolve().parents:
        ap.error('Run without -O, using an output directory outside the package.')
    orig={s:arg.base/f'policies-{s}.npz' for s in SEEDS}
    detail,*raw=summarize(ROOT,arg.six,orig)
    ci=bootstrap(*raw)
    arg.out.mkdir(parents=True,exist_ok=False)
    for name,rows in [('fixed_panels',detail),('fixed_intervals',ci)]:
        save(arg.out/(name+'.csv'),rows)
        expected=read(ROOT/'data'/(name+'.csv'))
        assert len(expected)==len(rows)
        for r,v in zip(rows,expected):
            for key,value in r.items():
                if isinstance(value,float):
                    assert abs(float(v[key])-value)<1e-5,(key,v[key],value)
                else:
                    assert v[key]==str(value),(key,v[key],value)
    print('Verified all 375 panel rows and 15 paired interval rows.')


if __name__=='__main__':
    main()
