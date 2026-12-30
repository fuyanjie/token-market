"""Independent public forecasting. We expose only fitted matrices and estimated costs.
All observed (fit, dev) solutions stay in the evaluator. No future estimates before the release gate.
"""
from predictors import *

from scipy.optimize import nnls
from scipy.special import expit
def ridge(x,y,r=12):
 a=np.c_[x.astype(float),np.ones(len(x))];c=np.eye(a.shape[1])*r;c[-1,-1]=0
 l=a.T@a+c;t=a.T@y.astype(float);w=np.linalg.solve(l,t)
 assert np.isfinite(w).all() and np.max(abs(l@w-t))<1.e-5*(1+np.max(abs(t)))
 return w
def apply(x,w):return np.c_[x.astype(float),np.ones(len(x))]@w
def features(d,tr,short=False):
 e=standard(d['extra'],tr,.25)
 x=design(d['x'],tr);z=x[:,:43]
 # sparse counts, two-feature interactions with public length/format only
 a=public_groups(d['extra'])
 pair=(np.eye(9)[a,:,None]*x[:,None,30:35]).reshape(len(x),-1)
 return np.c_[z,e,pair] if short else np.c_[z,e,pair,.5*x[:,43:]]
def forecast(d,sd,train=False):
 refs={r['file']:r['digest']for r in rows(T/'fit_base.csv')}
 ans={}
 for key in ([f'fold_{i}'for i in range(5)]if train else [f'model_{sd}']):
  f=P/'models'/(key+'.npz');assert sha(f)==refs[f.name]
  z=get(f);ii=z['positions']
  assert np.isfinite(z['forecasts']).all()
  for name,v in zip(z['models'],z['forecasts']):
   if name not in ans:ans[name]=np.zeros((len(d['g']),v.shape[1]),'f')
   ans[name][ii]=v
 return ans
def stages(d,sd):
 tr=ids(d['p']==0);ex=ids(d['p']!=0);oof=forecast(d,sd,True);other=forecast(d,sd)
 names=list(oof);a=np.stack([oof[j][tr]for j in names])
 out={k:np.where((d['p']>0)[:,None],v,oof[k])for k,v in other.items()}
 # Calibration supervised by OOF material forecasts. Separate single and path pools.
 stack=np.empty_like(out['Blend']);weights=[]
 for role,acts in [('single',S),('many',NEW)]:
  for var,t in enumerate([d['y'][tr],d['paid'][tr].sum(2)/SCALE,(d['reserve'][tr]+d['paid'][tr].cumsum(2)-d['paid'][tr]).max(2)/SCALE]):
   s=a[:,:,acts+var*N].astype(float);v=t[:,acts].astype(float)
   if var==0:s=s-s.mean(2,keepdims=True);v=v-v.mean(1,keepdims=True)
   w=nnls(s.reshape(len(names),-1).T,v.ravel())[0];w/=w.sum()
   stack[:,acts+var*N]=sum(w[i]*out[b][:,acts+var*N]for i,b in enumerate(names))
   weights+= [dict(part=role,component=var,**dict(zip(names,w)))]
 out['Stack']=stack
 # Separate skill supervision. Predict operation membership and mixture, not a permission to see it at test.
 a=features(d,tr);g=d['wide'][tr];f=folds(g,664)
 al=np.zeros((len(a),d['op'].shape[1]),float)
 for j in list(range(5))+[-1]:
  b=tr[f!=j];test=tr[f==j] if j>=0 else ex
  al[test]=apply(a[test],ridge(a[b],d['op'][b],10)).clip(0,1)
 z=np.c_[a,al*2,(al[:,:,None]*al[:,None,:]).reshape(len(a),-1)*3,(al[:,:,None]*d['x'][:,None,30:35]).reshape(len(a),-1)*4]
 rot=apply(z,ridge(z[tr],d['y'][tr],65)).clip(0,1)
 out['Skill']=stack.copy();out['Skill'][:,:N]=.45*rot+.55*out['Stack'][:,:N]
 # Conditional residual regularized towards format; no subproblem labels in the single supervision.
 out['Shrink']=stack.copy();out['Shrink'][:,:N]=.7*stack[:,:N]+.3*out['Format'][:,:N]
 for style,v in out.items():
  assert np.isfinite(v).all()
 return out,weights,al
LAM=[0.,.01,.025,.05,.075,.1,.15,.2,.3,.4,.5,.7,1.,1.5,2.,3.,5.,9.]
def bill(v):
 return v[:,:N],v[:,N:2*N],v[:,2*N:]
def propose(v,acts,lam,cap,slack=1.0):
 # Prices here are estimates at purchase time. True authorization is checked separately by the venue.
 q,c,h=bill(v);z=q[:,acts]-lam*c[:,acts]/1000
 if np.isfinite(cap):z=np.where(h[:,acts]*slack<=cap,z,-1000-c[:,acts]/100000.)
 return acts[(z-1.e-9*c[:,acts]).argmax(1)]
def static(d,ix):
 y,c,orders,done=accfee(d,ix);r=[]
 for j,a in enumerate(O):
  r.append(dict(contract=a,n=len(ix),success=y[:,j].mean(),fee=c[:,j].mean(),orders=orders[:,j].mean(),complete=done[:,j].mean(),limit=totcaps[j],authorization=d['reserve'][ix,j].max(1).mean()/SCALE))
 return r
def run(sd):
 d=DATA;de=panel(d,'dev');fore,w,al=stages(d,sd)
 metrics=[];a0=accfee(d,de)
 for k,v in fore.items():
  for lam in LAM:
   for name,acts in [('single',S),('joint',ALL)]:
    j=propose(v[de],acts,lam,1000)
    q,c,ct,ok=[pick(arr,j)for arr in a0]
    metrics.append(dict(seed=sd,predictor=k,menu=name,price=lam,n=len(j),success=q.mean(),fee=c.mean(),count=ct.mean(),coverage=ok.mean(),g88=(j==I['G88']).mean(),m9=(j==8).mean(),split=np.isin(j,PATH).mean(),repeat=np.isin(j,FOLLOW).mean()))
 for v in w:v.update(seed=sd)
 # OOF public forecasters form proposals. Stacking weights are trained meta parameters.
 f=P/'models'/f'stage{sd}.npz'
 write(f,dict(names=list(fore),v=np.stack(list(fore.values())).astype('f'),al=al.astype('f')))
 return metrics,w,dict(seed=sd,path=f.name,digest=sha(f),cpu=time.process_time())
def average(r,keys,measures):
 u=defaultdict(list)
 for row in r:u[tuple(row[k]for k in keys)].append(row)
 return [dict(dict(zip(keys,tag)),**{m:np.mean([v[m]for v in arr])for m in measures})for tag,arr in u.items()]
def bank(sd,only=None):
 f=P/'models'/f'stage{sd}.npz';assert sha(f)==next(r['digest']for r in rows(T/'stages.csv')if int(r['seed'])==sd)
 s=get(f);return {k:t for k,t in zip(s['names'],s['v'])if only is None or k in only}

def runall():
 global DATA
 DATA=load(True)
 with mp.get_context('fork').Pool(WORKERS) as pool:results=pool.map(run,seeds)
 w,weights,meta=map(list,zip(*results))
 write(T/'development.csv',itertools.chain.from_iterable(w))
 write(T/'stack_weights.csv',itertools.chain.from_iterable(weights))
 write(T/'stages.csv',meta)
if __name__=='__main__':runall()
