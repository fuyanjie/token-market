# 基于真实回执的买家评测
"""Offline, open Token Market buyer evaluation with measured cached purchases."""
from pathlib import Path
import json,runpy,sys,csv,hashlib,random
import numpy as np
from decimal import Decimal as D
from market import Market,bill
ROOT=Path(__file__).parent.resolve()
HOME=ROOT/'open'
SCALE=10**9
spec=json.loads((HOME/'spec.json').read_text())
keys=spec['order']
roles={k:i for i,k in enumerate(spec['roles'])}
book=spec['menu']
parts=['train','dev','cal','tn','ts','to']
def data():
    result={}
    for name in ['context','engine','usage']:
        with np.load(HOME/(name+'.npz'),allow_pickle=False) as f:
            result.update({k:f[k] for k in f.files})
    return result

def context(d,i):
    return dict(x=d['x'][i].tolist(),extra=d['extra'][i].tolist(),size=int(d['size'][i]),
                format=int(d['fmt'][i]),menu=list(keys))

def load(path,d):
    api=runpy.run_path(str(path))
    if 'fit' in api:
        ix=np.where(d['p']==0)[0]
        h={k:d[k][ix].copy() for k in ('x','extra','size','fmt','g','y','paid','reserve')}
        h.update(menu=list(keys),scale=SCALE)
        api['fit'](h)
    return api

def order(d,i,api,cash,m=None,t=0):
    view=context(d,i)
    view.update(balance=str(D(cash)/SCALE),remaining=41-t if t else 1)
    choice=api['choose'](view)
    if choice is not None and choice not in keys:raise ValueError('unsupported contract')
    paid=0; receipts=[];first=None;answer=None;rejected=0
    k=choice
    while k is not None and len(receipts)<len(book[k]):
        j=keys.index(k);a=len(receipts);slot=book[k][a];r=roles[slot]
        if [p['role'] for p in receipts]!=book[k][:a]:raise ValueError('incorrect prefix')
        inp=int(d['inputs'][i,r]);vis=int(d['outputs'][i,r]);cap=spec['cap'][r]
        shop=None
        if m is None:
            hold=int(d['reserve'][i,j,a]);fee=int(d['paid'][i,j,a])
        else:
            offers=[]
            for key,z in m.z.items():
                if key[1]!='M'+slot[-1] or key not in m.enabled:continue
                h=int(bill(key,z,inp,cap)*SCALE)
                if h<=cash-paid:offers.append((h,key,z))
            if not offers:break
            offers.sort()
            options=[dict(shop=key[0],hold=str(D(h)/SCALE))for h,key,z in offers]
            shop=api.get('shop',lambda v:v['offers'][0]['shop'])(dict(offers=options,role=slot,remaining=41-t,balance=str(D(cash-paid)/SCALE)))
            if shop not in [x['shop']for x in options]:raise ValueError('invalid shop')
            hold,key,z=next(x for x in offers if x[1][0]==shop)
            if m.allocate(key,authorized=True) is None:
                rejected=1;break
            fee=int(bill(key,z,inp,vis)*SCALE)
        if hold>cash-paid:break
        if not 0<fee<=hold:raise ValueError('settlement')
        paid+=fee
        receipts.append(dict(role=slot,shop=shop,paid=str(D(fee)/SCALE),hold=str(D(hold)/SCALE),
                             visible=vis,features=d['post'][i,r].tolist()))
        if a==0 and slot in keys:
            first=keys.index(slot);answer=first
        if len(receipts)==len(book[k]):answer=j
        if a==0 and slot in keys[:13] and 'after' in api:
            legal=[v for v in keys if book[v][0]==slot]
            independent=[v for v in keys[:13] if v!=slot] if m is None else []
            nxt=api['after'](dict(independent=independent,plan=k,receipt=json.loads(json.dumps(receipts[0])),legal=legal,balance=str(D(cash-paid)/SCALE)))
            if nxt is None:break
            if nxt in independent:
                nxt_index=keys.index(nxt)
                if m is not None:
                    raise ValueError('independent cascade available on fixed service only')
                extra=order(d,i,{'choose':lambda _:nxt},cash-paid)
                if extra['done']:
                    paid+=extra['paid']
                    receipts+=extra['receipts']
                    if 'keep' not in api or not api['keep'](json.loads(json.dumps(receipts))):
                        answer=nxt_index
                    k=nxt
                break
            if nxt not in legal:raise ValueError('successor not bound to paid receipt')
            k=nxt
        if len(receipts)>1 and len(receipts)==len(book[k]) and first is not None and 'keep' in api:
            if api['keep'](json.loads(json.dumps(receipts))):answer=first
    return dict(initial=choice,contract=k,calls=len(receipts),paid=paid,done=int(answer is not None),
                correct=int(d['y'][i,answer]) if answer is not None else 0,rejected=rejected,receipts=receipts)

def evaluate(path,out,panel,seed,budget,shared=False,thin=False):
    d=data();api=load(path,d)
    ix=np.flatnonzero(d['p']>=3 if panel=='transfer' else d['p']==parts.index(panel)).tolist()
    rng=random.Random(seed);rng.shuffle(ix)
    records=[];m=None
    observed=json.loads((HOME/'directory.json').read_text())
    counts={r['slot']:len({k[0] for k in r['rows'] if k[3]==0}) for r in observed}
    for pos,i in enumerate(ix):
        t=pos%40+1
        if not shared or t==1:
            cash=budget*SCALE
            if shared:
                m=Market(rotation=(pos//40+seed)%24,dynamic=True)
                m.enabled=set(m.z)
                if thin:
                    for mod,n in counts.items():
                        group=sorted([k for k in m.z if k[1]==mod])
                        pick=random.Random(f'{seed}-{pos}-{mod}-supply').sample(group,n)
                        m.enabled.difference_update(group)
                        m.enabled.update(pick)
                balances=[budget*SCALE]*5
        if shared:
            m.begin(t,1)
            priority=list(range(6));random.Random(f'{seed}-{pos}').shuffle(priority)
            for seat in priority:
                if seat==0:r=order(d,i,api,cash,m,t)
                else:
                    other=ix[(pos+seat*40)%len(ix)]
                    plan=['D8','D9','D8','D5','D8'][seat-1]
                    b=order(d,other,{'choose':lambda _:plan},balances[seat-1],m,t)
                    balances[seat-1]-=b['paid']
        else:r=order(d,i,api,cash)
        cash-=r['paid']
        if cash<0:raise ValueError('negative cash')
        r.update(panel=parts[d['p'][i]],remaining=cash)
        records.append(r)
    out.mkdir(parents=True,exist_ok=False)
    def summary(rows):
        n=len(rows)
        return dict(n=n,accuracy=sum(x['correct'] for x in rows)/n,mean_fee=sum(x['paid'] for x in rows)/SCALE/n,
                    calls=sum(x['calls'] for x in rows),complete=sum(x['done'] for x in rows),
                    rejected=sum(x['rejected'] for x in rows),score40=40*sum(x['correct'] for x in rows)/n)
    result=dict(track='supply-count' if thin else ('public-shared-honest' if shared else 'fixed'),panel=panel,seed=seed,budget=budget,
                buyer=hashlib.sha256(path.read_bytes()).hexdigest(),overall=summary(records),
                splits={v:summary([x for x in records if x['panel']==v]) for v in sorted(set(x['panel'] for x in records))})
    with (out/'orders.jsonl').open('w') as f:
        for r in records:f.write(json.dumps(r)+'\n')
    (out/'score.json').write_text(json.dumps(result,indent=2))
    print(result)
