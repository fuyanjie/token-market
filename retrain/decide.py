"""Public actions + gated, paid-row selectors, shared by the cap and market experiments.
This module returns proposed orders, never grades. Truth is used only by the ledger in evaluate().
"""
from literature import *
DIRECT=I['D9'];FIX='G88';SIGNAL=I['G88'];MULTI0=np.setdiff1d(NEW,[I['K88']])
def card(v):
 q,c,h=bill(v);return q.copy(),c,h
def hard(acts,noise=None):
 return {a:i for i,a in enumerate(acts)}
def score_gain(p,risk,ii,solo,many,lam,cap,kind='nominal'):
 # Both menus use the same question, wallet and eligible pre-order features.
 v=p[ii];a,c,h=card(v);ids0=np.arange(len(ii));s=a[ids0,solo];cc=c[ids0,solo]
 b=a[:,many]-s[:,None]
 if kind in ('gain','lcb','paired'):
  g=risk['gain'][ii][:,many]
  b=.57*b+.43*g
  if kind=='lcb':b-=.6*risk['gainerr'][ii][:,many]
  if kind=='paired':b=g
 if kind=='protect':b-=.10*risk['harm'][ii][:,many]+.2*risk['miss'][ii][:,many]
 if kind=='percost':b=b/(.5+np.maximum(0,c[:,many]-cc[:,None])/200.)
 b-=lam*(c[:,many]-cc[:,None])/1000
 if np.isfinite(cap):b=np.where(h[:,many]<=cap,b,-1.e5)
 return b
def routes(setname,allowed=None):
 sets={'path':PATH,'multi':NEW,'second':FOLLOW,'any':ALL,'g':np.array([SIGNAL]),'repeat':np.array([I['K88']]),'same':np.array([j for j in PATH if len(set(k[-1] for k in BOOK[O[j]]))==1]),'cross':np.array([j for j in PATH if len(set(k[-1]for k in BOOK[O[j]]))>1])}
 a=sets[setname];return a if allowed is None else np.intersect1d(a,allowed)
def proposal(p,fore,ii,solo,lam,cap,menu='multi',kind='nominal',allowed=None):
 aa=routes(menu,allowed)
 assert len(aa)
 val=score_gain(p,fore,ii,solo,aa,lam,cap,kind);k=val.argmax(1)
 return aa[k],pick(val,k)
def obs_adj(z,ii,j,visible):
 # Paid-only access. ii and visible must refer to exactly the same paid positions.
 f=features_paid(visible,z['fmt'][ii])
 return (f-z['center'][ii,j])@z['beta'][j]
def neural_delta(d,ii,role,receipt,network,short=None):
 if short is None:short=features(d,ids(d['p']==0),True)
 x=np.c_[short[ii],features_paid(receipt,d['fmt'][ii])].astype('f')
 out=predict(x,network);return out[:,:len(VERIFY)]-out[:,len(VERIFY):]
def cf_risk(q,c,h,delta,j,lam,cap,nn=None,allow=None):
 active=[k for k in VERIFY if int(O[k][1])-1==j and (allow is None or k in allow)]
 estimates=(q+delta).clip(0,1)
 gains=estimates[:,active]-estimates[:,[j]]
 if nn is not None:gains=.65*gains+.35*nn[:,[list(VERIFY).index(a)for a in active]]
 gains-=lam*(c[:,active]-c[:,[j]])/1000
 a=np.where(h[:,active]<=cap,gains,-1.e5)
 ch=a.argmax(1)
 return np.array(active)[ch],pick(a,ch)
def resale(ds,i,a,q0,z):
 # conditional adopter estimate; no use of grade, order identity or completion in any other branch
 return (q0+obs_adj(z,i,a,ds['post'][i,J[a]])[:,a]).clip(0,1)
def start_lens(d,ix):
 return d['size'][ix]
def earned(d,a,y,c,n,done,keep,new,first,ab,tok,esc):
 return dict(action=a.astype('i2'),y=y.astype('i1'),fee=c,calls=n.astype('i1'),done=done.astype('i1'),keep=keep.astype('i1'),post=new.astype('i1'),first=first.astype('i2'),attempt=ab.astype('i2'),out=tok,peak=esc)
def assess(d,ix,a,cap,z0=None,p=None,risk='none',lam=0,margin=0.,prebook=None,parallel=False,allow=None,network=None,short=None):
 # Evaluator acts as a cash ledger and releases features to the actor at a paid position only.
 if prebook is None:prebook=accfee(d,ix,cap,parallel)
 a=a.copy();v=a.copy();orig=a.copy();keep=np.zeros(len(a),bool);nu=np.zeros(len(a),bool)
 first=np.array([int(k[1])-1 if j in FOLLOW else j if j<ONE else -1 for j,k in enumerate(O)])[a]
 if risk!='none':
  q,c,h=bill(p[ix]);y0,c0,steps,ok=prebook
  for j in (4,7):
   u=ids((first==j)&(a!=I['K88'])&ok[:,j])
   if risk=='adopt' or not len(u):continue
   if risk=='only':u=u[np.isin(a[u],VERIFY)]
   i=ix[u];assert np.all(steps[u,j]==1)
   receipt=d['post'][i,J[j]]
   delta=obs_adj(z0,i,j,receipt)
   pred=neural_delta(d,i,j,receipt,network[j],short) if network is not None else None
   ch,m=cf_risk(q[u],c[u],h[u],delta,j,lam,cap,pred,allow)
   if risk=='only':
    ch=a[u];m=pick((q[u]+delta).clip(0,1),ch)-(q[u,j]+delta[:,j]).clip(0,1)-lam*(pick(c[u],ch)-c[u,j])/1000
   a[u]=np.where(m>margin,ch,j)
   nu[u]=a[u]!=j
  if risk not in ['take','noadopt']:
   for k in [*VERIFY,I['K88']]:
    u=ids((a==k)&(steps[:,k]==len(ORD[k])))
    if not len(u):continue
    j=int(O[k][1])-1;i=ix[u]
    old=resale(d,i,j,q[u,j],z0);latest=resale(d,i,k,q[u,k],z0)
    changed=d['digest'][i,J[k]]!=d['digest'][i,J[j]]
    keep[u]=changed&(old>latest+.005)
 y,cnt,orders,completed=(pick(v,a).copy()for v in prebook)
 y[keep]=d['y'][ix[keep],first[keep]]
 assert not ((orders==0)&completed).any()
 paid=d['paid'][ix,a];hq=d['reserve'][ix,a].copy()
 if parallel:
  mask=np.isin(a,[j for j,t in enumerate(O)if t[0] in 'JF']);hq[mask,0]+=hq[mask,1]
 billmask=np.arange(3)[None,:]<orders[:,None]
 escrow=np.where(billmask,hq+np.cumsum(paid,axis=1)-paid,0).max(1)/SCALE
 tok=usedout(d,ix,a,orders)
 assert np.all(escrow<=cap+1e-6) and np.allclose(cnt,(paid*billmask).sum(1)/SCALE)
 return earned(d,a,y,cnt,orders,completed,keep,nu,first,orig,tok,escrow)
def usedout(d,ix,a,n):
 table=np.array([r+[0]*(3-len(r))for r in ORD])
 return (d['outputs'][ix[:,None],table[a]]*(np.arange(3)<n[:,None])).sum(1)
def cascade(d,ix,p,z,cap,lam,prebook=None,as_cascade=True):
 q,c,h=bill(p[ix]);c0=c[:,:ONE];cov=z['cov'];q0=q[:,:ONE]
 first,pair=ext.first(q0,cov,c0,lam/1000.,h[:,:ONE]<=cap)
 if not as_cascade:first=propose(p[ix],S,lam,cap)
 book=accfee(d,ix,cap)if prebook is None else prebook
 obs=assess(d,ix,first,cap,prebook=book);n=len(ix);new=np.full(n,-1,int);keep=obs['keep']
 for j in S:
  u=ids((first==j)&(obs['done']==1))
  if not len(u):continue
  old=resale(d,ix[u],j,q0[u,j],z)
  cash=cap-obs['fee'][u]
  cand=ext.after(cov,first[u],q0[u],old,c0[u],lam/1000.,h[u,:ONE]<=cash[:,None])
  # A second contract unrelated to first is purchased only after its authorization succeeds.
  use=ids(cand>=0)
  for k in np.unique(cand[use]):
   select=ids(cand==k);assert k!=j
   take=select[d['reserve'][ix[u[select]],k,0]<=np.rint(cash[select]*SCALE)]
   if not len(take):continue
   tt=u[take];ii=ix[tt];new[tt]=k
   obs['peak'][tt]=np.maximum(obs['peak'][tt],obs['fee'][tt]+d['reserve'][ii,k,0]/SCALE)
   obs['fee'][tt]+=d['paid'][ii,k,0]/SCALE;obs['calls'][tt]+=1;obs['out'][tt]+=d['outputs'][ii,J[k]]
   bought=resale(d,ii,k,q0[tt,k],z)
   wins=bought>old[take]
   obs['y'][tt[wins]]=d['y'][ii[wins],k]
   obs['keep'][tt]=~wins;obs['post'][tt]=1
 assert (obs['fee']<=cap+1.e-6).all()
 obs['attempt']=new.astype('i2');return obs
def simplemet(d,ix,res):
 act=res['action'];used=(res['calls']>1)
 return dict(n=len(ix),score=res['y'].mean(),fee=res['fee'].mean(),done=res['done'].mean(),adoptkeep=res['keep'].mean(),calls=res['calls'].mean(),orders=used.mean(),trigger=np.isin(act,NEW).mean(),paths=np.isin(act,PATH).mean(),review=np.isin(act,FOLLOW).mean(),d9=(act==8).mean(),peak=res['peak'].mean(),out=res['out'].mean())
