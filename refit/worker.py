import os,sys,time,csv,fcntl,hashlib,json
if not __debug__:raise RuntimeError('Enable runtime checks')
from pathlib import Path
import numpy as np
root=Path.cwd();repo=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(repo),str(repo/'refit')]
os.environ['TM_RUN']=str(root/'bank')
import ten_pass as tp, schedules as sc, develop as de
import accelerate as gpu
c=tp.c
d=c.load();pr=c.get(c.HOME/'interventions.npz')
ev=c.ids(d['p']>=3)
assert len(ev)==4400
refs=[de.bank(seed,['Stack','Shrink','Format','Neural','Relative']) for seed in c.seeds]
assert all(np.isfinite(v).all() for bank in refs for v in bank.values())
z=de.postbank()
rows=[r for r in c.rows(c.T/'stack_weights.csv') if r['component']=='0']
weights=[]
for j,seed in enumerate(c.seeds):
 s,m=rows[2*j:2*j+2];assert int(s['seed'])==seed==int(m['seed']) and not float(m['Neural'])
 weights.append((float(s['Neural']),float(s['Relative']),float(m['Relative'])))
out=root/'private'/'fits';out.mkdir(exist_ok=True,parents=True)
sig=c.H({str(p):c.sha(p) for p in [repo/'SHA256SUMS',root/'bank/tables/stages.csv',root/'bank/tables/stack_weights.csv',root/'bank/tables/risk_sig.json',Path(__file__),repo/'refit/accelerate.py']})
def one(i):
 a,h,idx,f,prior=tp.inputs(d,pr,i,ev,sc,de)
 seq=np.stack([list(tp.schedules(d['d'][a],seed,(int(pr['orient'][i])+j)%8).values()) for j,seed in enumerate(c.seeds)],axis=1).reshape(15,800,40)
 x=np.stack([f[:3200]]*2)
 y=np.stack([np.c_[d['y'][a],np.log1p(d['paid'][a].sum(-1)/c.SCALE)/np.log(4097)].astype('f')]*2)
 x[1,h]=f[3200];y[1,h,:30]=d['y'][idx[0]];y[1,h,30:]=np.log1p(d['paid'][idx[0]].sum(-1)/c.SCALE)/np.log(4097)
 target=np.stack([y,y]);target[1,:,:,:30]-=prior[:3200];target[1,1,h,:30]=y[1,h,:30]-prior[3200]
 def fit(steps):
  aa=gpu.fit_abs(x,target,np.tile(seq.repeat(2,0),(2,1,1)),f[3200:],steps)
  aa[1]+=prior[3200:]
  bb=gpu.fit_ens(x,y,np.tile(seq.repeat(2,0),(3,1,1)),f[3200:],steps)
  assert np.isfinite(aa).all() and np.isfinite(bb).all()
  return [*aa,*bb]
 if i==0:
  small=fit(8);offset=prior[:3200].copy();offset[h]=prior[3200]
  control=tp.heads(sc,x[1],y[1],f[3200:],prior[3200:],offset,seq[0,:8],c.seeds[0])
  diffs=[float(abs(t-v[0,0,1,:,:t.shape[1]]).mean())for t,v in zip(control,small)]
  print('early',diffs,flush=True);assert max(diffs)<1e-4
 preds=fit(800)
 labels=[];allq=[];ans=[];cost=[];calls=[];actions=[]
 pre=de.accfee(d,idx)
 for arm,name in enumerate('MCT'):
  for j,base in enumerate(refs):
   for side in (0,1):
    vals=[v[arm,j,side,:,:n] for v,n in zip(preds,[30,30,13,13,30])]
    for arch,buyer,raw,bank,policy in tp.predictions(base,vals,idx,weights[j]):
     if not side:allq.append(np.pad(raw,((0,0),(0,30-raw.shape[1]))));continue
     res=de.choose(d,idx,bank,z,de.linemodel(c.spec['frozen'][policy]),pre=pre)
     labels.append([name,str(c.seeds[j]),arch,buyer])
     ans.append(res['y'][5:]);cost.append(res['fee'][5:]);calls.append(res['calls'][5:]);actions.append(res['action'][5:])
     allq.append(np.pad(raw,((0,0),(0,30-raw.shape[1]))))
 assert np.max(cost)<=1000.0001 and np.min(cost)>=0 and np.isfinite(allq).all()
 return dict(label=np.array(labels),q=np.array(allq).reshape(15,2,6,5,30).transpose(0,2,1,3,4).reshape(90,2,5,30),hit=np.asarray(ans,'u1'),fee=np.asarray(cost,'d'),calls=np.asarray(calls,'u1'),action=np.asarray(actions,'i2'),sig=sig,seq=c.hx(seq),pair=i)
g=int(os.environ['TM_CARD']);assert g in range(4)
for i in range(int(sys.argv[1])+g,int(sys.argv[2]),4):
 start=time.time();p=out/f'{i}.npz';receipt=p.with_suffix('.json')
 with p.with_suffix('.lock').open('a')as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  if receipt.exists():
   r=json.loads(receipt.read_text());assert r['sig']==sig and r['sha']==c.sha(p);continue
  v=one(i);c.write(p,v);c.write(receipt,dict(sig=sig,sha=c.sha(p),seconds=time.time()-start,device=g))
  print('signed',i,round(time.time()-start,3),flush=True)
