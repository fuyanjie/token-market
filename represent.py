# 供给、价格与负载的代表性分析
"""Audit supply, billing, load and utility without network access."""
import csv,gzip,json
from collections import defaultdict
import numpy as np
from real import ROOT,HOME,data
def save(f,rows):
    with f.open('w',newline='',encoding='utf8') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)

def q(x):return np.quantile(x,[.1,.5,.9,.99],method='lower').tolist()
def run(out):
    out.mkdir(parents=True,exist_ok=False)
    d=data();ix=d['p']>=3
    inp=d['inputs'][ix,:9];length=d['outputs'][ix,:9]
    shops=json.loads((ROOT/'market.json').read_text(encoding='utf8'))['rows']
    observed=json.loads((HOME/'directory.json').read_text())
    comparison=[]
    for i in range(9):
        model='M'+str(i+1)
        catalog=[(s,float(p),float(z))for s,_,m,_,p,z,*_ in shops if m==model]
        snap=next((v for v in observed if v['slot']==model),None)
        for name,items in [('TM',catalog),('OpenRouter',[(s,float(p)*1e6,float(z)*1e6) for s,_,_,status,p,z in snap['rows'] if status==0] if snap else [])]:
            if not items:continue
            a,b=np.array([x[1:]for x in items]).T
            ref=a*1024+b*128
            measured=inp[:,i].mean()*a+length[:,i].mean()*b
            comparison.append(dict(model=model,source=name,providers=len(set(x[0]for x in items)),listings=len(items),
             currency='micro-CNY' if name=='TM' else 'micro-USD',median_output_input=float(np.median(b/a)),
             reference_median=float(np.median(ref)),reference_spread=max(ref)/min(ref),
             actual_lengths_median=float(np.median(measured)),actual_lengths_spread=max(measured)/min(measured)))
    save(out/'supply.csv',comparison)
    az=json.loads((HOME/'workload.json').read_text())
    load=dict(azure=az,tm=dict(n=inp.size,context=q(inp),output=q(length),output_cap=96,orders_per_round=6,
         input_p50_delta=q(inp)[1]-az['context'][1],output_p50_delta=q(length)[1]-az['output'][1]))
    (out/'demand.json').write_text(json.dumps(load,indent=2))
    by=defaultdict(list)
    with gzip.open(HOME/'markets.csv.gz','rt') as f:
        for r in csv.DictReader(f):by[r['policy'],r['env'],r['scale']].append(r)
    totals=[];fixed={r['method']:r for r in csv.DictReader((ROOT/'data/reference.csv').open())}
    for (name,env,scale),rr in by.items():
        n=sum(int(t['n'])for t in rr)
        assert n==len(set(t['seed']for t in rr))*24*4400
        def mean(k):return sum(float(t[k]) for t in rr)/n
        totals.append(dict(policy=name,env=env,scale=scale,n=n,ug40=mean('UG'),correct=mean('correct'),fee=mean('fee'),calls=mean('calls'),
           stock=mean('stock'),lowcash=mean('lowcash'),forecast_error_ug=40*float(fixed[name]['score'])-mean('UG'),
           forecast_error_fee=float(fixed[name]['fee'])-mean('fee')))
    save(out/'environments.csv',totals)
    for r in csv.DictReader((ROOT/'data/market.csv').open()):
        k='UG' if r['measure']=='UG' else 'fee'
        def annual(name,seed):
            rr=[v for v in by[name,'4',r['scale']] if int(v['seed'])==seed]
            assert len(rr)==72
            return sum(float(v[k])for v in rr)/(4400*24)
        for i in range(5):
            diff=annual(r['strategy'],77135+i)-annual('Solo',77135+i)
            assert abs(diff-float(r['s'+str(i)]))<1e-4,(r['strategy'],k,diff,r['s'+str(i)])
    z=np.load(HOME/'paired.npz');v=z['loss'];delta=v[:,:,:,0]-v[:,:,:,1]
    mem=[]
    for k,arm in enumerate(['S2','CL','DS','T7']):
        x,s1,s2,n1,n2=delta[:,:,k].mean((0,1))
        a=z['accuracy'][:,:,k]
        mem.append(dict(arm=arm,pairs=800,seeds=5,original=x,same_op=s1,same_material=s2,other_material=n1,cross_domain=n2,
            item_specific=x-s1,material_specific=s2-n1,in_minus_out=(a[:,:,1]-a[:,:,0]).mean(),mask_minus_in=(a[:,:,2]-a[:,:,1]).mean()))
    save(out/'memory.csv',mem)
    print('Reconciled',len(by),'market settings and',len(mem),'memory schedules')
