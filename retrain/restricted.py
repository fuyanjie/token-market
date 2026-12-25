from fore import ridge,apply as linear
from schedules import *
def init(dim,actions,seed,dtype=np.float32):
    r=rng(seed,'initial')
    a=[]
    for v,w in [(dim,128),(128,64),(64,2*actions)]:
        a+=[r.normal(0,(2/v)**.5 if v!=64 else .04,(v,w)).astype(dtype),np.zeros(w,dtype=dtype)]
    return a
def fw(x,w):
    a,b,c,d,e,f=w
    h=np.maximum(x@a+b,0);t=np.maximum(h@c+d,0)
    return h,t,t@e+f
from scipy.special import ndtr
def expected(a,b,s):
 u=(a-b)/np.maximum(s,1.e-10)
 return b+(a-b)*ndtr(u)+s*np.exp(-.5*u*u)/np.sqrt(2*np.pi)
def first(q,cov,cost,lam=.00003,allowed=None):
 n=q.shape[-1];s=np.diag(cov);sd=np.sqrt(np.maximum(0,s[:,None]+s[None,:]-2*cov))
 v=expected(q[...,None,:],q[...,:,None],sd)-lam*(cost[...,None,:]+cost[...,:,None])
 j=np.arange(n);v[...,j,j]=q-lam*cost
 if allowed is not None:
  # Never put affordability sentinels into the posterior. If no estimate fits,
  # the lowest expected payment can still be submitted for a real quote.
  ok=allowed[...,None,:]&allowed[...,:,None]
  v=np.where(ok,v,-np.inf)
  v[...,j,j]=np.where(allowed.any(-1,keepdims=True),v[...,j,j],-cost)
 pair=v.reshape(q.shape[:-1]+(n*n,)).argmax(-1)
 r,h=pair//n,pair%n
 get=lambda a:np.take_along_axis(cost,np.array(a)[...,None],axis=-1)[...,0]
 return np.where(get(r)<=get(h),r,h),r!=h
def after(cov,spent,pred,keep,cost,lam=.00003,allowed=None):
 # Only the paid answer's posterior is supplied. Unobserved scores update via an estimated covariance.
 n=pred.shape[-1];d=cov.diagonal()
 k=np.maximum(1.e-6,d[spent])[...,None];w=cov[spent]/k
 mu=np.take_along_axis(pred,spent[...,None],axis=-1)
 q=(pred+(keep[...,None]-mu)*w).clip(0,1)
 disp=np.sqrt(np.maximum(0,d-cov[spent]**2/k))
 v=expected(q,keep[...,None],disp)-keep[...,None]-lam*cost
 v=np.where(np.arange(n)==spent[...,None],-np.inf,v)
 if allowed is not None:v=np.where(allowed,v,-np.inf)
 return np.where(v.max(-1)>1.e-10,v.argmax(-1),-1)
from scipy.special import softmax
# Leaves are integer indices in a fixed reward panel. Gate -> mode -> role -> model.
def blueprint(k=11,variant='full'):
 if variant=='edges':return (tuple(range(k)),((k,k+1),(k+2,k+3)))
 if variant=='roles':return (tuple(range(k)),(k,k+1))
 if variant=='full':return (tuple(range(k)),((k,k+1),k+2))
 raise ValueError(variant)
def compile_tree(tree):
 nodes=[];size=0
 def visit(v):
  nonlocal size
  if type(v)==int:return [v]
  offset=size;size+=len(v)
  parts=[visit(z) for z in v]
  nodes.append((offset,parts));return sum(parts,[])
 leaves=visit(tree)
 assert sorted(leaves)==list(range(len(leaves)))
 return list(reversed(nodes)),size,len(leaves)
def distribution(x,levels):
 nodes,size,n=levels;assert x.shape[1]>=size
 v=np.ones((len(x),n),float)
 a=np.full(len(x),-1)
 for offset,parts in nodes:
  p=softmax(x[:,offset:offset+len(parts)],axis=1)
  for j,part in enumerate(parts):v[:,part]*=p[:,j,None]
 return v
def action(x,levels,coin=None):
 nodes,size,n=levels
 if coin is not None:
  prob=distribution(x,levels)
  return np.minimum(n-1,(prob.cumsum(1)<coin[:,None]).sum(1))
 active=np.ones((len(x),n),'?')
 for offset,parts in nodes:
  k=x[:,offset:offset+len(parts)].argmax(1)
  for j,part in enumerate(parts):active[:,part]&=(k==j)[:,None]
 assert np.all(active.sum(1)==1)
 return active.argmax(1)
def grad(x,y,levels,tau=.015):
 v=distribution(x,levels);cost=y-tau*np.log(v.clip(1.e-25))
 nodes,size,n=levels;out=np.zeros_like(x)
 for offset,parts in nodes:
  p=softmax(x[:,offset:offset+len(parts)],axis=1)
  value=np.column_stack([(v[:,part]*cost[:,part]).sum(1) for part in parts])
  out[:,offset:offset+len(parts)]=p*value.sum(1,keepdims=True)-value
 return -(cost*v).sum(1).mean(),out/len(y)
def masfit(x,utility,levels,batches,sd):
 q=levels[1];w=init(x.shape[1],(q+1)//2,sd)
 m=[np.zeros_like(v) for v in w];var=[v.copy() for v in m]
 for step,batch in enumerate(batches,1):
  h,z,logits=fw(x[batch],w);obj,y=grad(logits,utility[batch],levels)
  j=(y@w[4].T)*(z>0);a=(j@w[2].T)*(h>0)
  gs=[x[batch].T@a,a.sum(0),h.T@j,j.sum(0),z.T@y,y.sum(0)]
  rate=.001/(1-.9**step)
  for i,t in enumerate(gs):
   m[i]*=.9;m[i]+=.1*t;var[i]*=.999;var[i]+=.001*t*t
   w[i]-=rate*m[i]/(np.sqrt(var[i]/(1-.999**step))+1.e-8)
 return w
from scipy.special import expit
from scipy.spatial.distance import cdist
def observe(z,outcome,tr,seed):
 count=np.bincount(z['fmt'][tr])[z['fmt'][tr]];n=len(tr);arms=outcome.shape[1]
 length=z['n'][tr,7];long=(z['cap'][tr,7]>512).astype(float)
 p=expit(-1.2+.5*long+.45*np.log1p(length/600));q=expit(4*p*(1-p)-.75+1/np.sqrt(count)-.1*np.log1p(length/600))
 def mixture(y):
  a=np.repeat(y[:,None]/(arms-1),arms,1)
  a[:,0]=1-y
  return a
 prior=mixture(p);probe=mixture(q);prob=.85*prior+.15*probe
 r=rng(seed,'behavior')
 explore=r.random(n)<.15
 u=r.random(n);chosen=np.where(explore[:,None],probe,prior)
 if arms==2:
  pick=(u<chosen[:,1]).astype(int)
 else:pick=(u[:,None]>chosen.cumsum(1)).sum(1).clip(0,arms-1)
 assert np.allclose(prob.sum(1),1) and prob.min()>.02
 y=outcome[tr,pick].copy()
 return dict(arm=pick,prob=prob,Y=y,explore=explore)
def estimate(x,action,y,fit,arms,see):
 h=[]
 for j in range(arms):
  a=fit[action[fit]==j];assert len(a)
  h.append(linear(x[see],ridge(x[a],y[a],24.)))
 e=np.stack(h,axis=1);e[:,:,0]=e[:,:,0].clip(0,1);e[:,:,1:]=np.maximum(e[:,:,1:],0.)
 return e
def dr(est,a,y,prob):
 q=est.copy();u=np.arange(len(a))
 q[u,a]+=(y-est[u,a])/prob[u,a,None]
 return q[:,1:]-q[:,:1]
def resample(g,r):
 a=np.argsort(g);b=g[a];gg=np.unique(g);v=r.choice(gg,len(gg),replace=True)
 left=np.searchsorted(b,v);right=np.searchsorted(b,v,side='right')
 q=np.repeat(left-np.r_[0,np.cumsum((right-left)[:-1])],right-left)+np.arange(sum(right-left))
 return a[q]
def support(x,y,a,p,k=64):
 # Block distances limit peak memory for open-panel inference.
 res=[];k=min(k,len(x))
 for j in range(0,len(y),192):
  dist=cdist(y[j:j+192],x,'sqeuclidean')
  ix=np.argpartition(dist,k-1,axis=1)[:,:k]
  bank=[]
  for i in range(p.shape[1]):
   w=(a[ix]==i)/p[ix,i]
   bank.append(w.sum(1)**2/np.maximum(1.e-9,(w*w).sum(1)))
  res.append(np.column_stack(bank))
 return np.vstack(res)
def target(z,tr,seed,log,scale):
 x0=design(z["x"],tr)[:,:43].astype(float);x=x0[tr];groups=z['g'][tr]
 action,prob,y=(log[k]for k in ['arm','prob','Y'])
 n,k=prob.shape;f=folds(groups,seed)
 oof=np.empty((n,k,y.shape[-1]));ne=np.empty((n,k));var=np.empty((n,k-1))
 for j in range(5):
  a=ids(f!=j);b=ids(f==j)
  assert not set(groups[a])&set(groups[b])
  ne[b]=support(x[a],x[b],action[a],prob[a])
  oof[b]=estimate(x,action,y,a,k,b)
  bootstrap=[]
  for it in range(12):
   r=a[resample(groups[a],rng(seed,['carl',j,it]))]
   if len(set(action[r]))<k:continue
   state=estimate(x,action,y,r,k,b)
   bootstrap.append(dr(state,action[b],y[b],prob[b])@scale)
  assert len(bootstrap)>1
  var[b]=np.var(np.stack(bootstrap),axis=0,ddof=1)
 d=oof[:,1:]-oof[:,:1];corr=dr(oof,action,y,prob)
 return x0,d,corr,ne,var
def carlfit(z,tr,dev,cal,seed,log,paired_dev,paired_cal,coeff=np.array([1.,-.03,0.])):
 # No evaluation responses or unobserved fit outcomes in this interface.
 assert (z['p'][tr]==0).all()and (z['p'][dev]==1).all()and (z['p'][cal]==2).all()
 x,raw,phi,ne,var=target(z,tr,seed,log,coeff)
 n,k=var.shape;v=x[tr]
 best=None;n_eff=np.minimum(ne[:,1:],ne[:,:1])
 d=(paired_dev[:,1:]-paired_dev[:,:1])@coeff;c=(paired_cal[:,1:]-paired_cal[:,:1])@coeff
 for gamma in [0.,1.,10.,100.]:
  rho=n_eff/np.maximum(1.e-9,n_eff+gamma*var)
  t=raw+(phi-raw)*rho[:,:,None]
  model=ridge(v,t.reshape(n,-1),72.)
  m=linear(x[dev],model).reshape(len(d),k,-1)@coeff
  err=float(((m-d)**2).mean())
  if best is None or err<best[0]:best=(err,gamma,rho,t,model)
 _,gm,rho,t,model=best
 pred=linear(x,model).reshape(len(x),k,-1)
 tau=pred@coeff
 alt=[]
 for r in range(5):
  sample=resample(z['g'][tr],rng(seed,'adv'+str(r)))
  alt.append(linear(x,ridge(v[sample],t[sample].reshape(len(sample),-1),72.)).reshape(len(x),k,-1)@coeff)
 noise=np.std(np.stack(alt),axis=0,ddof=1)
 scale=np.sqrt(noise**2+np.std(tau[dev]-d,axis=0,ddof=1)**2+1.e-12)
 q=np.sort((tau[cal]-c)/scale[cal],axis=0)
 def tail(alpha):return q[min(len(q),math.ceil((len(q)+1)*(1-alpha)))-1]
 radius=tail(.1)
 ac,prob=log['arm'],log['prob']
 loc=support(v,x,ac,prob)
 enough=np.minimum(loc[:,1:],loc[:,:1])>=1.-1.e-8
 lower=tau-scale*radius;sim=tau-scale*tail(.1/k)
 def policy(v):
  v0=np.where(enough,v,-np.inf)
  return (v0.max(1)>0)*(v0.argmax(1)+1)
 meta=dict(seed=seed,arms=k+1,n=n,dev=len(dev),calibration=len(cal),logged=n,probes=int(log['explore'].sum()),logged_spend=log['Y'][:,1].sum()*1000,probe_spend=log['Y'][log['explore'],1].sum()*1000,paired_spend=(paired_dev[:,:,1].sum()+paired_cal[:,:,1].sum())*1000,min_propensity=prob.min(),max_propensity=prob.max(),train_support=int((n_eff>=1.-1e-8).all(1).sum()),mean_ess_min=n_eff.mean(),gamma=gm,rho=rho.mean(),radius_mean=radius.mean(),probe_rate=.15)
 for code in range(k+1):meta['observed_'+str(code)]=int((ac==code).sum())
 return dict(policy=policy(lower),point=policy(tau),corrected=policy(sim),tau=tau,low=lower,supported=enough,scale=scale,pred=pred,dr=phi,rho=rho,advantage_label=t@coeff),meta
