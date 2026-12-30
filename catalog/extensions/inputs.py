"""Training-only supervisor. The comparator receives no future payments or unpaid receipts."""
import hashlib,json
from pathlib import Path
from collections import Counter
import numpy as np
from policies import validation_features

P=Path(__file__).resolve().parent
CFG=json.loads((P/'protocol.json').read_text())
UNIT=CFG['scale']
CASH=CFG['cash']*UNIT
SPEC=json.loads((P.parent/'open/spec.json').read_text())
MENU=SPEC['order']
BOOK=SPEC['menu']
ROLES=SPEC['roles']
LIMITS=dict(zip(ROLES,SPEC['cap']))
SIZES=np.array([len(BOOK[k]) for k in MENU])
IDX={a:i for i,a in enumerate(MENU)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def public(d,ix):
    return np.column_stack([d['x'][ix],d['extra'][ix],np.log1p(d['size'][ix]),
                            np.eye(13)[d['fmt'][ix]]]).astype(float)


def audit_structure(d):
    p=d['p']
    assert p.shape==(14400,) and np.bincount(p).tolist()==CFG['splits']
    assert len(MENU)==30 and len(set(MENU))==30 and len(ROLES)==47
    assert SPEC['seeds']==CFG['seeds']
    groups=[set(d['g'][p==j]) for j in range(6)]
    assert all(len(g)*4==CFG['splits'][j] for j,g in enumerate(groups))
    assert len(set.union(*groups))==3600 and set(Counter(d['g']).values())=={4}
    assert np.isfinite(public(d,np.arange(len(p)))).all()
    assert BOOK['K88']==['D8','S8','K88'] and [LIMITS[k] for k in ['D8','P8','H8']]==[96,224,352]
    wide=d['wide']
    clean=(p>=3)&~np.isin(wide,wide[p<3])
    return dict(split=CFG['splits'],core_groups=3600,weak_groups=len(set(wide)),
                evaluation=int((p>=3).sum()),core_eval=len(set(d['g'][p>=3])),
                weak_eval=len(set(wide[p>=3])),weak_clean=int(clean.sum()),
                retained_groups=len(set(wide[clean])),public_dim=public(d,[0]).shape[1])


def training_checkout(y,paid,reserve,j):
    """One initial contract per row, no extra decisions. Preserve a paid direct fallback."""
    y=np.asarray(y);paid=np.asarray(paid);reserve=np.asarray(reserve)
    r=np.arange(len(y))
    a=paid[r,j];h=reserve[r,j]
    present=np.arange(3)<SIZES[j,None]
    need=a.cumsum(1)-a+h
    valid=np.logical_and.accumulate(present&(need<=CASH),axis=1)
    steps=valid.sum(1)
    done=steps==SIZES[j]
    score=np.where(done,y[r,j],0)
    for k in np.unique(j):
        path=BOOK[MENU[k]]
        if len(path)>1 and path[0] in IDX:
            m=(j==k)&~done&(steps>0)
            score[m]=y[m,IDX[path[0]]]
    charge=(a*valid).sum(1)
    return score.astype(float),charge/UNIT,np.where(present,need,0).max(1)/UNIT,steps


class Feedback:
    """Bandit training interface. One submitted action per row. No reward vector is returned."""
    def __init__(self,t,arms,seed,method):
        self._train=t
        self._arms=np.array([IDX[a] for a in arms])
        self._touched=np.zeros(len(t.x),np.int8)
        self._method=method
        self._rng=np.random.default_rng([seed,490])
        self._log=[]
        self._prior_calls=0
        self._prior_fee=0.
    def observe(self,i,a):
        if not (0<=i<len(self._touched) and 0<=a<len(self._arms)) or self._touched[i]:
            raise ValueError("Out-of-range or duplicate bandit read")
        self._touched[i]=1
        t=self._train
        j=int(self._arms[a])
        # Only touch the selected ledger's steps. The buyer sees a paid final score and fee.
        fee=0
        k=MENU[j]
        n=0
        for pos in range(len(BOOK[k])):
            if fee+int(t._h[i,j,pos])>CASH:
                break
            fee+=int(t._a[i,j,pos])
            n+=1
        if n==len(BOOK[k]):
            v=int(t._y[i,j])
        elif n>0 and BOOK[k][0] in IDX:
            v=int(t._y[i,IDX[BOOK[k][0]]])
        else:
            v=0
        self._log.append([int(i),j,v,fee,n])
        return v,fee/UNIT
    def prior(self):
        if self._method!='PILOT' or self._touched.any():
            raise ValueError("Invalid prior access")
        t=self._train
        labels,n=np.unique(t._wide,return_counts=True)
        cand=labels[n==4]
        selected=self._rng.permutation(cand)[:400]
        mask=np.isin(t._wide,selected)
        assert mask.sum()==1600
        assert not set(t._g[mask])&set(t._g[~mask])
        assert not set(t._wide[mask])&set(t._wide[~mask])
        self._touched[mask]=2
        j=self._arms
        h=t._h[np.ix_(mask,j)][:,:,0]
        charged=(h<=CASH)
        y=t._y[np.ix_(mask,j)]*charged
        self._prior_calls=int(charged.sum())
        self._prior_fee=float((t._a[np.ix_(mask,j)][:,:,0]*charged).sum()/UNIT)
        return mask,y.astype(float),h/UNIT
    def audit(self):
        assert self._touched.min()>0
        logs=np.array(self._log,dtype='int64')
        assert len(logs)==len(set(logs[:,0]))
        assert len(logs)==(6400 if self._method=='PILOT' else 8000)
        self._train.trajectory=logs
        return dict(training_rows=8000,stream=len(logs),stream_arms=len(set(logs[:,1])),
                    prior_rows=int((self._touched==2).sum()),prior_cells=int((self._touched==2).sum()*len(self._arms)),
                    training_calls=int(logs[:,4].sum())+self._prior_calls,
                    training_bill=float(logs[:,3].sum()/UNIT)+self._prior_fee,
                    stream_sha=hashlib.sha256(logs.tobytes()).hexdigest())


class Training:
    """All arrays are sliced to p=0 before any model is constructed."""
    def __init__(self,d):
        ix=np.flatnonzero(d['p']==0)
        assert len(ix)==8000
        self.x=public(d,ix)
        self._y,self._a,self._h,self._post,self._outputs,self._g,self._wide=(
            d[k][ix].copy() for k in ('y','paid','reserve','post','outputs','g','wide'))
        self.trajectory=None
        assert set(np.unique(self._y))=={0,1}
    def feedback(self,arms,seed,method):
        if method not in ('PILOT','UniScale'):raise ValueError(method)
        return Feedback(self,arms,seed,method)
    def outcomes(self,arms):
        self._known=set(arms)
        data=[training_checkout(self._y,self._a,self._h,np.full(len(self.x),IDX[a])) for a in arms]
        y,c,h,n=(np.stack(v,axis=1) for v in zip(*data))
        return y,c,h,dict(training_rows=len(y),cells=int(y.size),training_bill=float(c.sum()),
                          training_calls=int(n.sum()))
    def validation_data(self,arms):
        rows=[];truth=[]
        extra_cells=extra_calls=extra_fee=0
        for key in arms:
            j=IDX[key]
            r=ROLES.index(key)
            assert BOOK[key]==[key]
            ix=np.flatnonzero(self._h[:,j,0]<=CASH)
            if key not in self._known:
                extra_cells+=len(self.x)
                extra_calls+=len(ix)
                extra_fee+=int(self._a[ix,j,0].sum())
            rows.extend(validation_features(key,self._post[i,r],self._outputs[i,r]) for i in ix)
            truth.extend(self._y[ix,j])
        return np.stack(rows),np.array(truth,float),dict(post_rows=len(rows),extra_cells=extra_cells,
                    extra_calls=extra_calls,extra_fee=extra_fee/UNIT)
