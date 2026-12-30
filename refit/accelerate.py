"""Manual vector-Jacobian for independent batched replicas, full FP32. Adam states are per replica."""
import os,numpy as np,schedules as sc
from core import seeds
import torch
from functools import lru_cache
assert int(os.environ['TM_CARD']) in range(8)
torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.backends.cuda.matmul.allow_tf32=False
assert torch.cuda.device_count()==1
dev='cuda';t=lambda x:torch.as_tensor(x,device=dev)
SH=[(307,128),(1,128),(128,64),(1,64),(64,60),(1,60)]
widths=[int(np.prod(q)) for q in SH]
@lru_cache(None)
def init(sd):return np.concatenate([a.ravel()for a in sc.init0(307,60,int(sd))])
def views(w):return [a.view(-1,*q)for a,q in zip(torch.split(w,widths,1),SH)]
def fwd(x,w):
 l=torch.baddbmm(w[1],x,w[0]).relu_()
 m=torch.baddbmm(w[3],l,w[2]).relu_()
 return torch.baddbmm(w[5],m,w[4]),l,m
def score(x,w):return fwd(x,w)[0]
def cpu(z):return z.detach().cpu().numpy()
ini=t(np.stack([init(sd)for _ in range(6)for sd in seeds for side in range(2)]))
fac=t(np.r_[np.ones(30),np.full(30,.1)].astype('f')*(2./30/40))
def fit_abs(x,y,b,xt,steps=800,ini=ini,fac=fac):
 w=ini.clone();v=torch.zeros_like(w);u=torch.zeros_like(w);ww=views(w)
 seq=t(b.transpose(1,0,2).copy()).long();idx=torch.arange(60,device=dev)[:,None]
 X=t(x).repeat(30,1,1)
 Y=t(y).repeat(1,15,1,1).reshape(60,3200,60)
 for j in range(steps):
  k=j+1;s=seq[j];xx=X[idx,s];yy=Y[idx,s]
  p,l,m=fwd(xx,ww)
  e=(p-yy)*fac
  z0=torch.bmm(e,ww[4].transpose(1,2)).mul_(m>0);a=torch.bmm(z0,ww[2].transpose(1,2)).mul_(l>0)
  grad=torch.cat([r.flatten(1)for r in (torch.bmm(xx.transpose(1,2),a),a.sum(1),torch.bmm(l.transpose(1,2),z0),z0.sum(1),torch.bmm(m.transpose(1,2),e),e.sum(1))],1)
  v.mul_(.9).add_(grad,alpha=.1);u.mul_(.999).addcmul_(grad,grad,value=.001)
  w.addcdiv_(v,(u/(1-.999**k)).sqrt_().add_(1e-8),value=-.001/(1-.9**k))
 assert torch.isfinite(w).all()
 return cpu(score(t(xt).expand(60,-1,-1),ww)[:,:,:30]).reshape(2,3,5,2,len(xt),30)
def initpad(sd,n):
 w=sc.init0(307,2*n,sd)
 w[-2:]=[np.pad(a,((0,0),(0,60-2*n))) if a.ndim==2 else np.pad(a,(0,60-2*n)) for a in w[-2:]]
 return np.concatenate([a.ravel()for a in w])
N=[13,13,30];size=60
ini=t(np.stack([initpad(sd,n)for n in N for arm in range(3) for sd in seeds for side in range(2)]))
a0=np.arange(60)
mask=t(np.repeat(np.array([a0<n for n in N],dtype='f'),30,0))[:,None,:]
rank=t(np.repeat(np.array([0,1.5,1.5],'f'),30))[:,None,None]
fac=t(np.repeat(np.array([np.r_[np.ones(n),np.full(n,.1),np.zeros(60-2*n)]*(2./n/40) for n in N],'f'),30,0))[:,None,:]
den=mask.sum(2,keepdim=True)
def fit_ens(x,y,b,xt,steps=800,ini=ini,fac=fac):
 w=ini.clone();v=torch.zeros_like(w);u=torch.zeros_like(w);ww=views(w)
 seq=t(b.transpose(1,0,2).copy()).long();idx=torch.arange(90,device=dev)[:,None]
 X=t(x).repeat(45,1,1)
 Y=t(np.concatenate([np.pad(y[:,:,np.r_[0:n,30:30+n]],((0,0),(0,0),(0,60-2*n))) for n in N])).reshape(3,2,3200,60).repeat(1,15,1,1).reshape(90,3200,60)
 for j in range(steps):
  k=j+1;s=seq[j];xx=X[idx,s];yy=Y[idx,s]
  p,l,m=fwd(xx,ww)
  de0=p-yy;e=de0*fac+rank*fac*mask*(de0-(de0*mask).sum(2,keepdim=True)/den)
  z0=torch.bmm(e,ww[4].transpose(1,2)).mul_(m>0);a=torch.bmm(z0,ww[2].transpose(1,2)).mul_(l>0)
  grad=torch.cat([r.flatten(1)for r in (torch.bmm(xx.transpose(1,2),a),a.sum(1),torch.bmm(l.transpose(1,2),z0),z0.sum(1),torch.bmm(m.transpose(1,2),e),e.sum(1))],1)
  v.mul_(.9).add_(grad,alpha=.1);u.mul_(.999).addcmul_(grad,grad,value=.001)
  w.addcdiv_(v,(u/(1-.999**k)).sqrt_().add_(1e-8),value=-.001/(1-.9**k))
 assert torch.isfinite(w).all()
 return cpu(score(t(xt).expand(90,-1,-1),ww)[:,:,:30]).reshape(3,3,5,2,len(xt),30)
