"""Bounded adaptations of the three literature controls. CARL has single-action training feedback.
No appendix or original paper numbers are claimed. Empirical support for the log is archived."""
from risk import *
def constraint_test():
 r=rng(832,'test');tree=ext.compile_tree(((0,1),((2,3),4)))
 x=r.normal(size=(23,tree[1]));y=r.normal(size=(23,5));f,g=ext.grad(x,y,tree)
 h=r.normal(size=x.shape)
 assert abs(((ext.grad(x+1e-6*h,y,tree)[0]-ext.grad(x-1e-6*h,y,tree)[0])/2.e-6)-(g*h).sum())<1.e-6
 assert np.max(abs(ext.distribution(x,tree).sum(1)-1))<1e-12
 # Exact expectation at zero variance and unbiased reconstruction under an enumerated logger.
 assert np.allclose(ext.expected(np.array([.1,.4]),np.array([.2,.15]),np.array([0.,0.])),[.2,.4])
 prob=np.array([[.6,.1,.3]]);z=r.random((1,3,3));v=r.random((1,3,3))
 c=sum(p*ext.dr(z,np.array([j]),v[:,j],prob) for j,p in enumerate(prob[0]))
 assert np.allclose(c,v[:,1:]-v[:,:1])
def trial(sd):
 d=DATA;tr=ids(d['p']==0);dv=ids(d['p']==1);cal=ids(d['p']==2);n=len(d['p'])
 z=design(d['x'],tr);tree=ext.compile_tree(((tuple(range(9)),(9,10),(11,12)),(tuple(I[k] for k in ['V88','V85','V83','V58']), (I['K88'],)),(tuple(I[k]for k in ['Y55','Y85','Y88']),tuple(I[k]for k in ['G55','G85','G88'])),(tuple(I[k]for k in ['F558','F858','F888']),tuple(I[k]for k in ['J558','J858','J888']))))
 coin=rng(sd,'mas').random(n)
 q,c,calls,ok=accfee(d,tr)
 ix=np.r_[tr,dv,cal];a,b,_,_=accfee(d,ix)
 def encode(ix,acts):
  y,fee,nq,ok=accfee(d,ix)
  return np.stack([y[:,acts],fee[:,acts]/1000.,nq[:,acts]/3.],2)
 # Restrict to a menu that can be supported by single-action logs.
 ext0=dict(x=d['x'],g=d['wide'],fmt=d['fmt'],p=d['p'],n=np.repeat(d['size'][:,None],8,1),cap=np.full((n,8),96))
 archive={};details=[]
 for label,alts in [('two',['D9','G88']),('five',['D9','G88','J558','Y88','V58'])]:
  cfgs=np.array([I[t]for t in alts]);f=np.zeros((n,len(alts),3))
  f[tr]=encode(tr,cfgs)
  history=ext.observe(ext0,f,tr,sd);del f
  for key,value in history.items():archive['logged_'+label+'_'+key]=value
  res,stat=ext.carlfit(ext0,tr,dv,cal,sd,history,encode(dv,cfgs),encode(cal,cfgs),coeff=np.array([1.,-.025,0.]))
  assert ((history['prob']>0)&(history['prob']<1)).all()
  for mode in ['policy','point','corrected']:archive['CARL_'+label+'_'+mode]=cfgs[res[mode]]
  archive['carl_margin_'+label]=res['low'];archive['full_DR_'+label]=res['dr'];archive['carl_supp_'+label]=res['supported']
  stat.update(mode=label,menu='+'.join(alts));details.append(stat)
 for lam in [0.,.025,.15,.35]:
  for name in (['shuffle','tail','chain']if lam==.025 else ['shuffle']):
   seq=[]
   order=ROT[seeds.index(sd)]
   for ep in range(8):
    ix=rng(sd,['perm',ep]).permutation(len(tr))
    if name=='chain'or name=='tail'and ep<7:ix=ix[np.argsort(np.argsort(order)[d['d'][tr][ix]],kind='stable')]
    seq.append(ix)
   batches=np.stack(seq).reshape(-1,40)
   assert (np.bincount(batches.ravel())==8).all()
   w=ext.masfit(z[tr],q-lam*c/1000,tree,batches,sd)
   logits=ext.fw(z,w)[-1];p=ext.distribution(logits,tree)
   assert np.allclose(p.sum(1),1.,atol=1.e-6)
   for k,j in [('arg',ext.action(logits,tree)),('sample',ext.action(logits,tree,coin)),('leaf',p.argmax(1))]:
    archive[f'Mas_{name}_{lam}_{k}']=j.astype('i2')
   archive[f'mas_p_{name}_{lam}']=p.astype('f')
 f=P/'models'/f'external{sd}.npz';write(f,archive)
 return details,dict(seed=sd,variants=len(archive),sha=sha(f),cpu=time.process_time())
def main():
 global DATA
 enter('literature');constraint_test();DATA=load(True)
 with mp.get_context('fork').Pool(WORKERS)as pool:r=pool.map(trial,seeds)
 write(T/'literature.csv',[m[1]for m in r]);write(T/'log_support.csv',itertools.chain.from_iterable(m[0]for m in r))
 leave(seeds=5,mas=30,carl=10)
def extfile(seed):
 f=P/'models'/f'external{seed}.npz';assert sha(f)==next(v['sha']for v in rows(T/'literature.csv')if int(v['seed'])==seed)
 return get(f)
if __name__=='__main__':main()
