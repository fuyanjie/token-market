"""Independent ledger reconstruction. No buyer code is called on the evaluation panels."""
import numpy as np
import hashlib,json,csv
from collections import Counter
from pathlib import Path
from inputs import CFG,UNIT,CASH,MENU,SIZES,BOOK,IDX,ROLES,Training,training_checkout,sha
import real


def selftest(d):
    ix=np.flatnonzero(d['p']==0)
    # Across all contracts compare many seeded rows plus high-reserve rows with the public evaluator.
    for j,key in enumerate(MENU):
        peak=np.max(d['reserve'][ix,j]+np.cumsum(d['paid'][ix,j],1)-d['paid'][ix,j],axis=1)
        s=np.unique(np.r_[ix[:8],ix[peak.argsort()[-2:]],ix[np.argmin(np.abs(peak-CASH))]])
        y,c,h,n=training_checkout(d['y'][s],d['paid'][s],d['reserve'][s],np.full(len(s),j))
        for t,i in enumerate(s):
            r=real.order(d,int(i),dict(choose=lambda _:key),CASH)
            assert r['correct']==int(y[t]) and r['calls']==n[t] and abs(r['paid']/UNIT-c[t])<1e-8
    z=real.order(d,int(ix[0]),dict(choose=lambda _: 'D8'),0)
    assert z['calls']==0 and z['paid']==0 and z['correct']==0
    try: real.order(d,int(ix[0]),dict(choose=lambda _: 'D8',after=lambda _:'V58'),CASH)
    except ValueError as e:assert 'bound' in str(e)
    else:raise ValueError('invalid predecessor not rejected')
    fb=Training(d).feedback(['D8'],77135,'UniScale')
    fb.observe(0,0)
    try:fb.observe(0,0)
    except ValueError:pass
    else:raise ValueError('duplicate observation')
    from policies import adjust
    inv=np.eye(5)
    theta=np.zeros(5)
    x=np.random.default_rng(17).normal(size=(20,5))
    for v in x:adjust(inv,theta,v,1.)
    assert np.allclose(theta,np.linalg.solve(np.eye(5)+x.T@x,x.T@np.ones(20)))
    print('Training-only contract, credit, prefix, bandit and solver checks passed',flush=True)


def check_ledger(d,rows,subset,arms,is_select):
    assert np.array_equal(rows[:,0],subset) and rows.shape==(len(subset),13)
    for row in rows:
        i,j,nxt,keep,correct,amount,count,done,peak,holds=row[:10]
        assert keep in (0,1) and -1<=j<len(MENU) and -1<=nxt<len(MENU)
        assert j<0 or MENU[j] in arms
        if nxt>=0:
            assert is_select and j>=0
            first=MENU[j]
            assert (first=='D8' and MENU[nxt] in ('H8','P8')) or (first in ('H8','P8') and MENU[nxt]=='D9')
        if keep:
            assert nxt>=0 and count==2
        if j<0:
            assert not any(row[3:10]) and (row[10:]==-1).all()
            continue
        steps=[(j,t,s) for t,s in enumerate(BOOK[MENU[j]])]
        if nxt>=0:steps.append((nxt,0,MENU[nxt]))
        spent=auth=high=0
        roles=[]
        final=-1
        for route,t,role in steps:
            h=int(d['reserve'][i,route,t]);c=int(d['paid'][i,route,t])
            assert 0<c<=h
            if h>CASH-spent:break
            auth+=h
            high=max(high,h+spent)
            spent+=c
            roles.append(ROLES.index(role))
            if role in IDX and not (nxt>=0 and route==nxt and keep):final=IDX[role]
        assert list(row[10:])==roles+[-1]*(3-len(roles))
        assert (high,auth,spent,len(roles))==(peak,holds,amount,count) and 0<=amount<=peak<=CASH
        assert done==int(final>=0) and correct==(int(d['y'][i,final]) if final>=0 else 0)


def save(p,rr):
    with p.open('w',newline='',encoding='utf8')as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rr)


def loaded(path):
    return json.loads(path.read_text())


def review_stream(d,root,k,record):
    a=record['audit']
    if 'stream' not in a:return
    tr=np.flatnonzero(d['p']==0)
    with np.load(root/'streams'/(k+'.npz'),allow_pickle=False)as z:
        ar=z['stream']
    assert hashlib.sha256(ar.tobytes()).hexdigest()==a['stream_sha']
    ids,j,y,c,n=ar.T
    assert len(set(ids))==len(ids)==a['stream']
    assert ids.min()>=0 and ids.max()<8000
    if record['method']=='PILOT':
        assert np.all(j<9) and len(ids)==6400
        left=np.setdiff1d(tr,tr[ids])
        assert not set(d['wide'][left])&set(d['wide'][tr[ids]])
    else:assert len(ids)==8000
    # Independent streaming charge check, including the retained first answer on partial completion.
    ii=tr[ids]
    paid=d['paid'][ii,j]
    hold=d['reserve'][ii,j]
    in_path=np.arange(3)<SIZES[j,None]
    ok=np.cumprod(in_path&(np.cumsum(paid,1)-paid+hold<=CASH),axis=1)
    assert np.array_equal(n,ok.sum(1)) and np.array_equal(c,(paid*ok).sum(1))
    actual=np.where(n==SIZES[j],d['y'][ii,j],0)
    for route,key in enumerate(MENU):
        if len(BOOK[key])>1 and BOOK[key][0] in IDX:
            m=(j==route)&(n>0)&(n<SIZES[j])
            actual[m]=d['y'][ii[m],IDX[BOOK[key][0]]]
    assert np.array_equal(y,actual)

def verify(d,root,frozen):
    paths=root/'tables'
    dev=np.flatnonzero(d['p']==1)
    ix=np.flatnonzero(d['p']>=3)
    masks={'all':np.ones(len(ix),bool),'tn':d['p'][ix]==3,'ts':d['p'][ix]==4,'to':d['p'][ix]==5,
           'weak_clean':~np.isin(d['wide'][ix],d['wide'][d['p']<3])}
    training=[];decisions=[];routes=[];scores=[];details=[]
    for method in CFG['grid']:
        chosen=frozen['selected'][method]
        selection=[]
        for j,val in enumerate(CFG['grid'][method]):
            n=correct=amount=0
            for seed in CFG['seeds']:
                k=f'{method}_{seed}_{j}'
                cfg=loaded(root/'fits'/(k+'.json'))
                assert cfg['signature']==frozen['signature'] and cfg['param']==val
                f=root/'fits'/(k+'.npz')
                assert sha(f)==cfg['model_sha']==frozen['models'][k]
                with np.load(f,allow_pickle=False)as model:
                    arms=model['arms'].tolist()
                    price=float(model['price']) if 'price' in model else ''
                    target=float(model['target']) if 'target' in model else ''
                    order='|'.join(arms[i] for i in model['order']) if 'order'in model else ''
                review_stream(d,root,k,cfg)
                a=cfg['audit']
                training.append(dict(method=method,seed=seed,grid=j,parameter=val,selected=int(j==chosen),
                    rows=a['training_rows'],full_supervision=a.get('cells',0)+a.get('extra_cells',0),
                    prior_cells=a.get('prior_cells',0),chosen_only=a.get('stream',0),paid_post=a.get('post_rows',0),
                    calls=a['training_calls']+a.get('extra_calls',0),
                    bill=a['training_bill']+a.get('extra_fee',0),cpu_s=cfg['cpu'],
                    price=price,target=target,order=order,actions='|'.join(arms)))
                path=root/'dev'/(k+'.npz')
                assert sha(path)==cfg['dev_sha']
                with np.load(path,allow_pickle=False)as ds:raw=ds['ledger']
                check_ledger(d,raw,dev,arms,method=='Select-Then-Decompose')
                n+=len(raw);correct+=int(raw[:,4].sum());amount+=int(raw[:,5].sum())
                assert cfg['dev']['correct']==int(raw[:,4].sum()) and cfg['dev']['amount']==int(raw[:,5].sum())/UNIT
                if j!=chosen:continue
                path=root/'held'/(k+'.npz')
                report=loaded(path.with_suffix('.json'))
                assert report['freeze']==sha(root/'freeze.json') and report['sha']==sha(path)
                with np.load(path,allow_pickle=False) as ds:ar=ds['ledger']
                check_ledger(d,ar,ix,arms,method=='Select-Then-Decompose')
                for panel,mask in masks.items():
                    v=ar[mask]; q=ix[mask]
                    scores.append(dict(method=method,seed=seed,panel=panel,n=len(q),
                        clusters=len(set(d['g'][q])),wide=len(set(d['wide'][q])),
                        correct=int(v[:,4].sum()),amount=int(v[:,5].sum())/UNIT,bills=int(v[:,6].sum()),
                        done=int(v[:,7].sum())))
                options=Counter(ar[:,1])
                for j0 in sorted(options):
                    rows=ar[ar[:,1]==j0]
                    routes.append(dict(method=method,seed=seed,initial=MENU[j0] if j0>=0 else 'STOP',
                        n=len(rows),correct=int(rows[:,4].sum()),calls=int(rows[:,6].sum()),amount=int(rows[:,5].sum())/UNIT))
                advanced=ar[:,2]>=0
                chosenlen=np.where(ar[:,1]>=0,SIZES[ar[:,1]],0)
                needs=chosenlen+advanced
                second=advanced&(ar[:,6]==2)
                adopted=second&(ar[:,3]==0)
                pre=d['y'][ix[adopted],ar[adopted,1]]
                post=ar[adopted,4]
                decisions.append(dict(method=method,seed=seed,parameter=val,n=len(ix),
                    stop=int((ar[:,1]<0).sum()),blocked=int((ar[:,6]<needs).sum()),
                    multi=int((ar[:,6]>1).sum()),three=int((ar[:,6]==3).sum()),
                    extra_asked=int(advanced.sum()),extra_paid=int(second.sum()),
                    keep=int(ar[:,3].sum()),adopt=int(adopted.sum()),
                    corrected=int((post>pre).sum()),spoiled=int((post<pre).sum()),
                    max_cash=int(ar[:,8].max())/UNIT,
                    holds=int(ar[:,9].sum())/UNIT,returned=int((ar[:,9]-ar[:,5]).sum())/UNIT,
                    eval_cpu_s=report['cpu'],digest=report['sha']))
                assert report['result']['correct']==int(ar[:,4].sum())
            assert n==6000
            selection.append((correct/n-CFG['dev_penalty']*(amount/UNIT/n)/CFG['cash'],-amount,-j))
        assert chosen==-max(selection)[2]
    for name,rows in [('training',training),('routes',routes),('scores',scores),('decisions',decisions)]:
        save(paths/(name+'.csv'),rows)
    assert len(scores)==150 and len(training)==90 and len(decisions)==30
    result=dict(status='PASS',protocol=frozen['protocol'],engine=sha(Path(real.__file__)),
                fit_count=len(training),selected_count=len(decisions),eval_seed_tasks=len(ix)*len(decisions),
                dev_seed_tasks=len(dev)*len(training),n=len(ix),
                weak_clean=int(masks['weak_clean'].sum()),freeze=sha(root/'freeze.json'),
                tables={p.name:sha(p)for p in sorted(paths.glob('*.csv'))})
    (root/'verified.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('Reconciled',json.dumps(result,sort_keys=True))
