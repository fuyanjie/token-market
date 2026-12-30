"""Learning contractual increments with paired, cross-fitted single-machine reference.
The posterior function has no grade argument. Receipt covariates are never inputs to pre-purchase heads.
"""
from fore import *
import restricted as ext
VERIFY=np.array([i for i,o in enumerate(O)if o[0]=='V'])
def features_paid(a,f):
 # Width 18, plus interaction terms with the requested format. No external execution.
 return np.c_[a*2.,(np.eye(5)[f,:,None]*a[:,None,:]).reshape(len(a),-1)*2.]
def posterior(t,i,j,receipt):
 # Single decision call uses only a task's public features and the queried paid answer.
 ft=np.r_[receipt*2.,(np.eye(5)[t['fmt'][i],:,None]*receipt[None,:]).ravel()*2.]
 return (ft-t['center'][i,j])@t['beta'][j]
def crossfit(d,base):
 tr=ids(d['p']==0);f=folds(d['wide'][tr],1042)
 x=features(d,tr,True);s=d['post'];n=len(d['p']);p=len(x[0])
 y=d['y'][tr].astype(float)
 keep=np.r_[S,VERIFY,I['K88']];b0=np.zeros((n,N,108),'f')
 beta=np.zeros((N,108,N),'f');oof=np.zeros((len(tr),ONE),'f');sh=np.zeros((len(tr),N,N),'f')
 # Residual corrections: orthogonalize against pre-order covariates.
 for j in keep:
  feat=features_paid(s[:,J[j]],d['fmt'])
  target=np.column_stack([feat[tr],y])
  for h in [0,1,2,3,4,-1]:
   a=ids(f!=h);k=ids(f==h) if h>=0 else None
   w=ridge(x[tr[a]],target[a],64.)
   e=target[a]-apply(x[tr[a]],w);w2=ridge(e[:,:108],e[:,108:],22.)[:-1]
   if h==-1:
    beta[j]=w2;b0[:,j]=apply(x,w[:,:108])
   else:
    v=target[k,:108]-apply(x[tr[k]],w[:,:108])
    sh[k,j]=v@w2
    if j<ONE:oof[k,j]=sh[k,j,j]
 cov=np.cov(oof,rowvar=False)
 assert np.linalg.eigvalsh(cov).min()>-1e-8
 # Sequence-aware residual head, first answer conditional, computed only after purchasing the relevant receipt.
 return dict(center=b0,beta=beta,cov=cov,fmt=d['fmt']),sh
def route_labels(d,tr,oof):
 # Bias-free: Blend is decomposed as four predictors each trained off the wide material.
 v=oof['Blend'][tr];sol=propose(v,S,0,1000)
 y0,c,_,q=accfee(d,tr,1000)
 y=y0.astype(float);z=y-pick(y,sol)[:,None]
 ct=c-pick(c,sol)[:,None]
 ans=np.c_[z>0,z<0,ct/1000.,q<1]
 return sol,ans
def learnrisk():
 enter('postbank');d=load(True);t=ids(d['p']==0)
 b=forecast(d,seeds[0],True);o=b['Blend'];q,sh=crossfit(d,o);v=features(d,t)
 sol,target=route_labels(d,t,b);idx=np.arange(len(t))
 reps=[];g=d['wide'][t];ug,uu=np.unique(g,return_inverse=True)
 for j in range(10):
  if j:
   w=rng(9260,j).poisson(1,len(ug))[uu]
   a=np.repeat(t,w);u=np.repeat(idx,w)
  else:a=t;u=idx
  reps.append(apply(v,ridge(v[a],target[u],150.)).astype('f'))
 vals=np.stack(reps);delta=vals[:,:,:N]-vals[:,:,N:2*N]
 q.update(gain=delta[0],gainerr=delta[1:].std(0,ddof=1),rescue=vals[0,:,:N].clip(0,1),harm=vals[0,:,N:2*N].clip(0,1),miss=vals[0,:,3*N:].clip(0,1),costdelta=vals[0,:,2*N:3*N]*1000.)
 checks=[]
 for j in list(S)+list(VERIFY)+[I['K88']]:
  v0=o[t,j];v1=(v0+sh[:,j,j]).clip(0,1);truth=d['y'][t,j]
  checks.append(dict(action=O[j],n=len(t),oof_before=np.mean((v0-truth)**2),oof_paid=np.mean((v1-truth)**2),sd=sh[:,j,j].std()))
 write(T/'post_checks.csv',checks)
 f=P/'models/post.npz';write(f,q)
 t1=dict(train=t,gap=target,reference=sol,sh=sh);write(P/'models/risk-train.npz',t1)
 a=q['beta'].astype(float)
 assert np.isfinite(a).all()
 write(T/'risk_sig.json',dict(seed=1042,rows=len(t),train=hx(t),post=sha(f),risk=sha(P/'models/risk-train.npz'),reference=hx(sol)))
 leave(contracts=len(checks),rows=len(t),labelled=len(t)*N)
def postbank():
 f=P/'models/post.npz';assert sha(f)==read(T/'risk_sig.json')['post']
 return get(f)

if __name__=='__main__':learnrisk()
