from core import *
from public_features import design
from buyer_network import init,predict
from scipy.special import expit
def init0(dim,outputs,seed):
 v=init(dim,seed)
 if outputs!=18:
  v[-2:]=[rng(seed,['out',outputs]).normal(0,.04,(64,outputs)).astype('f'),np.zeros(outputs,'f')]
 return v
def fit(x,y,batches,seed,weight=None,observe=None,at=(),drop=None,rank=0):
 assert x.dtype==y.dtype==np.float32 and len(y)==len(x)
 w=init0(x.shape[1],y.shape[1],seed);v=[np.zeros_like(a)for a in w];u=[a.copy()for a in v]
 fac=np.asarray(weight if weight is not None else np.ones(y.shape[1]),'f')*(2./max(1,y.shape[1]//2)/40)
 at=set(at)
 if 0 in at:observe(0,w)
 for j,b in enumerate(batches,1):
  xx=x[b];r=np.maximum(xx@w[0]+w[1],0);p=np.maximum(r@w[2]+w[3],0);pred=p@w[4]+w[5]
  grad=(pred-y[b])*fac
  if rank:
   k=y.shape[1]//2;dy=y[b,:k];de=pred[:,:k]-dy
   grad[:,:k]+=rank*fac[:k]*(de-de.mean(1,keepdims=True))
  if drop is not None:grad*=drop[b]
  g=(grad@w[4].T)*(p>0);e=(g@w[2].T)*(r>0)
  gr=(xx.T@e,e.sum(0),r.T@g,g.sum(0),p.T@grad,grad.sum(0))
  alpha=.001/(1-.9**j);beta=1-.999**j
  for i,t in enumerate(gr):
   v[i]*=.9;v[i]+=.1*t;u[i]*=.999;u[i]+=.001*(t*t)
   w[i]-=alpha*v[i]/(np.sqrt(u[i]/beta)+1e-8)
  if j in at:observe(j,w)
 assert all(np.isfinite(v).all() for v in w)
 return w
def folds(g,seed,parts=5):
 u,inv=np.unique(g,return_inverse=True)
 return (rng(seed,'group-fold').permutation(len(u))%parts)[inv]
def prior(groups,y,q,alpha=24.):
 u,inv=np.unique(np.r_[groups,q],return_inverse=True);out=np.zeros((len(u),y.shape[1]))
 np.add.at(out,inv[:len(y)],y)
 n=np.bincount(inv[:len(y)],minlength=len(u))[:,None]
 return ((out+alpha*y.mean(0))/(n+alpha))[inv[len(y):]].astype('f')
def soft(x,g,fmt,y,seed):
 # Same-format conditional effects have to agree across two other disjoint material sets.
 f=folds(g,seed);r=y.copy();w=np.zeros_like(y)
 for j in range(5):
  vv=f==j;cnt=[];mu=prior(fmt[~vv],y[~vv],fmt[vv])
  for k in [1,3]:
   z=np.isin((f-j)%5,[k,k+1])
   assert not set(g[vv])&set(g[z])
   a=x[z].astype(float);b=x[vv].astype(float)
   y0=y[z]-prior(fmt[z],y[z],fmt[z]);cnt.append(b@np.linalg.solve(a.T@a+20*np.eye(a.shape[1]),a.T@y0))
  s,t=cnt;agree=(s*t>0)*np.clip(1-abs(s-t)/(abs(s)+abs(t)+.05),0,1)
  alpha=.10+.35*agree
  target=mu+.5*(s+t)
  r[vv]=(1-alpha)*y[vv]+alpha*np.clip(target,0,1)
  w[vv]=alpha
 return r,w
