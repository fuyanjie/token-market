"""Predictions from public text. Only supplied training targets, never future lengths.
Forecasting includes no evaluator reads. Predictions for evaluation panels remain sealed until freeze.
"""
from schedules import *
from knowledge import public_groups
from scipy.spatial.distance import cdist
from scipy.linalg import solve
from scipy.sparse import csr_matrix
from scipy.special import softmax
def standard(a,tr,sd=.25):
 return ((a-a[tr].mean(0))/np.maximum(sd,a[tr].std(0))).clip(-5,5)
def codebooks(d):
 z=get(HOME/'lexical.npz')
 return csr_matrix((z['v'],z['indices'],z['ptr']),shape=tuple(z['shape']))
def lin(x,y,tr,te,k=20):
 a=x[tr].astype(float);b=x[te].astype(float);alpha=a.mean(0)
 a-=alpha;b-=alpha;mu=y.mean(0)
 return b@solve(a.T@a+k*np.eye(a.shape[1]),a.T@(y-mu),assume_a='pos',check_finite=False)+mu
def forest_fit(z,y,sd,trees=48):
 # Fit each node exclusively from examples in training. No target batch is a function argument.
 pr=rng(sd,'forest');rmax=z.shape[1];h=y[:,:ONE]
 def grow(a,depth):
  if len(a)<40 or depth==10:return y[a].mean(0)
  f=pr.choice(rmax,min(28,rmax),replace=False)
  dif=z[a[:,None],f];u=pr.uniform(.15,.85,size=len(f))*(dif.max(0)-dif.min(0))+dif.min(0)
  mask=(dif<u).astype('f');n=mask.sum(0);e=h[a].astype('f')
  score=((mask.T@e-n[:,None]*e.mean(0))**2).sum(1)/np.maximum(1.,n*(len(a)-n));score[np.minimum(n,len(a)-n)<12]=-1.
  k=score.argmax()
  if score[k]<=0:return y[a].mean(0)
  left=mask[:,k].astype(bool)
  # Preserve the prior right-first DFS and the specified 90% subsample.
  return int(f[k]),float(u[k]),grow(a[~left],depth+1),grow(a[left],depth+1)
 return [grow(pr.permutation(len(z))[:len(z)*9//10],0)for _ in range(trees)]
def forest_apply(model,t,ncols):
 result=np.zeros((len(t),ncols))
 for node in model:
  todo=[(node,np.arange(len(t)))]
  while todo:
   leaf,d=todo.pop()
   if not len(d):continue
   if isinstance(leaf,tuple):
    j,u,r,l=leaf;ask=t[d,j]<u
    todo.extend([(l,d[ask]),(r,d[~ask])])
   else:result[d]+=leaf
 return result/len(model)
def forest(x,tr,te,y,sd,trees=48):
 return forest_apply(forest_fit(x[tr],y,sd,trees),x[te],y.shape[1])
def kernel(d,tr,te,y,sd):
 x=d['x'];extra=standard(d['extra'],tr,.4);f=x[:,30:43]
 t=TEXT;shape=standard(x[:,:30],tr,.25);z=standard(x[:,171:],tr,.20)
 # normalized lexical kernel, public task and material similarity. Nystrom features fitted only on train.
 r=rng(sd,'nys');ans=[];tok=r.choice(tr,min(850,len(tr)),replace=False)
 a=np.c_[.19*shape,.19*extra,1.1*f].astype('f')
 body=x[:,171:].astype('f');small=x[:,43:171].astype('f')
 tf=t[tok].T;s=x[tok];p1=[];p2=[]
 for ix in np.array_split(np.r_[tr,te],max(1,(len(tr)+len(te))//700)):
  mat=body[ix]@body[tok].T;lex=(t[ix]@tf).toarray()
  ar=np.exp(-.55*cdist(a[ix],a[tok],'sqeuclidean'))
  pub=lex*(.6+.4*mat)
  p1.append((ar+.65*pub+.45*ar*mat+.15*lex).astype('f'))
  p2.append((.35*lex+.65*lex**3+.6*(ar*mat)+.5*ar**.5+.20*mat).astype('f'))
 ai=ids(np.ones(len(tr),bool));av=np.arange(len(tr),len(tr)+len(te))
 for kk,(klist,lam) in enumerate([(p1,2.5),(p2,.45)]):
  w=np.vstack(klist);ans.append(lin(w,y,ai,av,lam))
 return ans
def runfold(t):
 tr,te,rep,seed=t;d=DATA
 assert not np.intersect1d(d['wide'][tr],d['wide'][te]).size or rep==-1
 if rep==-1:assert not set(d['g'][tr])&set(d['g'][te])
 assert not d['p'][tr].any()
 f=d['fmt'];g=d['wide'][tr];x=design(d['x'],tr)
 extra=standard(d['extra'],tr,.35).astype('f')
 sh=np.c_[x[:,:43],extra].astype('f');gross=d['paid'][tr].sum(-1)/SCALE
 reserve=d['reserve'][tr];cash=(reserve+d['paid'][tr].cumsum(2)-d['paid'][tr]).max(-1)/SCALE
 yy=d['y'][tr].astype('f');fit=np.c_[yy,gross,cash].astype(float)
 out={}
 st=time.process_time();k=public_groups(d['extra'])
 edge=np.searchsorted(np.quantile(d['size'][tr],[.15,.35,.5,.65,.85]),d['size'])
 for name,gg,alpha in [('Global',f*0,0.1),('Format',f,.01),('Length',edge,.1),('FormatLength',f*10+edge,8.),('Rule',k+20*f,6.)]:
  out[name]=prior(gg[tr],fit,gg[te],alpha=alpha)
 out['Ridge']=lin(x,fit,tr,te,20)
 out['Public']=lin(np.c_[sh,x[:,43:]],fit,tr,te,38)
 out['Trees']=forest(np.c_[sh,x[:,43:59]],tr,te,fit,seed)
 out['Kernel'],out['Lexical']=kernel(d,tr,te,fit,seed)
 out['Blend']=np.mean([out[k]for k in ['Kernel','Trees','Lexical','Public']],axis=0)
 # Same topology per learned network, no post-purchase data.
 for name in ['Neural','Relative','Smooth']:
  targ=np.c_[yy,np.log1p(gross)/np.log(4097)].astype('f')
  if name=='Smooth':targ[:,:N]=soft(x[tr],g,f[tr],yy,seed)[0]
  z=np.c_[x,.35*extra].astype('f');seq=np.vstack([rng(seed,['perm',e]).permutation(len(tr)) for e in range(8)])
  # Per-fold tails are handled explicitly in fitting. No repeat to pad a short batch.
  batches=[a[i:i+40] for a in seq for i in range(0,len(a),40)]
  net=globals()['fit'](z[tr],targ,batches,seed,np.r_[np.ones(N),np.full(N,.1)],rank=1.5 if name=='Relative' else 0)
  q=predict(z[te],net)[:,:N]
  # Match single fitting supervision exactly for single heads.
  tar=targ[:,np.r_[S,S+N]];net1=globals()['fit'](z[tr],tar,batches,seed,np.r_[np.ones(ONE),np.full(ONE,.1)],rank=1.5 if name=='Relative' else 0)
  q[:,:ONE]=predict(z[te],net1)[:,:ONE]
  out[name]=np.c_[q,out['Blend'][:,N:]]
 out['Ensemble']=.58*out['Blend']+.14*(out['Neural']+out['Smooth']+out['Relative'])
 res=np.stack(list(out.values())).astype('f');assert np.isfinite(res).all()
 res[:,:,:N]=res[:,:,:N].clip(0,1)
 res[:,:,N:]=np.maximum(1.,res[:,:,N:])
 return rep,seed,te,res,list(out),dict(seed=seed,fold=rep,train=len(tr),test_or_infer=len(te),groups=len(set(g)),cols=sh.shape[1],cpu=time.process_time()-st,fit=hx(tr),apply=hx(te))
def main():
 global DATA,TEXT
 enter('learn');DATA=load(True)

 TEXT=codebooks(DATA);d=DATA;tr=ids(d['p']==0)
 write(P/'public.npz',dict(v=TEXT.data,indices=TEXT.indices,ptr=TEXT.indptr,shape=TEXT.shape))
 folds0=folds(d['wide'][tr],661)
 work=[(tr[folds0!=j],tr[folds0==j],j,seeds[0]) for j in range(5)]+[(tr,ids(d['p']!=0),-1,s) for s in seeds]
 stats=[];pos=np.zeros(len(d['p']),int)
 with mp.get_context('fork').Pool(WORKERS)as pool:
  for fold,sd,te,raw,names,stat in pool.imap_unordered(runfold,work):
   tag=f'fold_{fold}'if fold>=0 else f'model_{sd}';f=P/'models'/(tag+'.npz')
   stat.update(file=f.name);write(f,dict(positions=te,forecasts=raw,models=names))
   stat['digest']=sha(f);stats.append(stat);pos[te]+=1
   print(tag,stat['cpu'],flush=True)
 assert (pos[tr]==1).all() and (pos[d['p']!=0]==5).all()
 write(T/'fit_base.csv',stats);leave(folds=5,nseeds=5)
if __name__=='__main__':main()
