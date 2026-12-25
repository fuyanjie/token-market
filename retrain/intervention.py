from schedules import *
from batch_groups import grouped
def keyskill(d):
 return (d['op'].astype(int)@(1<<np.arange(10)))
def four(dom,skill,seed,rot,mix):
 n=len(dom);h=n//40;w=h//8
 assert h in (80,200) and w%5==0
 # Train-only grouping, angular breadth measured independently. Bins may cut ties.
 r=rng(seed,'semantic4');orig=np.lexsort((r.permutation(n),skill)).reshape(8,w,40)
 for k in range(8):r.shuffle(orig[k],axis=0)
 grp=orig[ROT[rot]].reshape(h,40)
 # a repeat distance of five updates v a full pass, exactly same batches
 b=np.arange(h).reshape(8,w)
 same=b.reshape(-1);spread=b.T.reshape(-1)
 placebo=rng(seed,'pseudogroups').permutation(h)
 out={}
 for name,path in [('C',same),('D',spread),('P',placebo)]:
  v=grp[path];out[name+'L']=np.vstack([np.tile(v,(7,1)),mix])
  if name!='P':out[name+'S']=np.vstack([np.tile(v.reshape(-1,5,40),(1,7,1)).reshape(-1,40),mix])
 return out
def check(b,idx,d):
 assert len(b)==len(idx)//5 and b.shape[1]==40
 assert np.min(np.diff(np.sort(b,axis=1),axis=1))>0 and np.all(np.bincount(b.ravel(),minlength=len(idx))==8)
def times(batch,ix,dom):
 where=ids((batch==ix).any(1))
 assert len(where)==8
 last=where[-1]+1;release=last;d=dom[ix];u=dom[batch]
 while release<len(batch)and (u[release]==d).all():release+=1
 # The end of the last pure run of this domain irrespective of the mixed suffix.
 e=ids((u==d).all(1));exit=e[-1]+1 if len(e) else len(batch)
 return np.array([0,where[0],where[0]+1,last,release,*[last+j if last+j<=len(batch)else -1 for j in (1,8,40)],*[len(batch)*v//8 for v in [1,2,4,6,7]],exit,len(batch)],'i')
ARMS=['S2','CL','DS','T7']
LAGS=['init','before','after','last','lag40','end']
SIGNALS=['OUT','IN','masked_G88']
def trial(i,j,arms):
 d=DATA;v=VM;idx=v['base'][i];slot=v['slot'][i];probe=v['read'][i];dom=d['d'][idx];sd=seeds[j];rot=(int(v['orient'][i])+j)%8
 x0,h=probe[0],idx[slot];other=np.delete(idx,slot);exclude=np.r_[probe,h]
 assert len(set(idx))==3200 and not np.isin(d['wide'][other],d['wide'][exclude]).any() and not d['p'][np.r_[idx,exclude]].any()
 assert dom[slot]==d['d'][x0] and len(set(d['g'][exclude]))==4
 # Paired arms use the same background-only standardization. Never condition the order on x or h scores.
 ix=np.r_[idx,probe,TEST]
 z=design(d['x'][ix],np.delete(np.arange(len(idx)),slot));px=z[3200:3205];readout=z[3205:]
 skills=SK[idx].copy();skills[slot]=skills[int(other_index(len(idx),slot,sd,i))]
 seq=grouped(dom,sd,[rot],want=['T7'])
 acts={'S2':seq['S2'],'T7':seq['T7.'+str(rot)]};acts.update(four(dom,skills,sd,rot,seq['S2'][-80:]))
 y=Y[idx].copy();a=z[:3200].copy();wgt=np.r_[np.ones(N),np.full(N,.1)].astype('f')
 mask=np.ones_like(y);mask[slot,[I['G88'],N+I['G88']]]=0
 # Head mask is applied to both fee and quality targets. No residual, teacher, oracle or label-selected feature.
 pack=[]
 for arm in arms:
  batch=acts[arm];check(batch,idx,d);t=times(batch,slot,dom)[[0,1,2,3,7,-1]]
  z0=[];ans=[];state=[]
  for side in range(3):
   a[slot]=px[0] if side else z[slot]
   y[slot]=Y[x0 if side else h]
   snap={}
   def record(step,w):snap[step]=predict(px,w)
   w=fit(a,y,batch,sd,wgt,record,t,mask if side==2 else None)
   if side==2 and i==0 and j==0 and arm=='S2':
    test_y=y.copy();test_y[slot,[I['G88'],N+I['G88']]]=999
    assert hx(*fit(a,test_y,batch,sd,wgt,drop=mask))==hx(*w)
   z0.append(np.array([snap[k] if k>=0 else np.full((5,2*N),np.nan,dtype='f') for k in t]))
   state.append(hx(*w));post=predict(readout,w)
   ans.append(post[:,:N].clip(0,1).argmax(1).astype('u1'))
  assert np.array_equal(z0[0][:2],z0[1][:2]) and np.array_equal(z0[0][:2],z0[2][:2])
  pack.append(dict(t=t,z=np.stack(z0),action=np.stack(ans),model=np.asarray(state,'S64'),schedule=hx(batch)))
 return {k:np.array([a[k]for a in pack])for k in pack[0]}
def other_index(n,slot,sd,i):
 k=int(rng(sd,['untag',int(i)]).integers(n-1));return k+(k>=slot)

def job(pair):
 i,j=pair
 r=trial(i,j,ARMS)
 ix=VM['read'][i]
 q=r['z'][:,:,-1,:,:N]
 loss=((q-Y[ix,:N])**2).mean(-1)
 effects=loss[:,0]-loss[:,1]
 a=r['action']
 success=DATA['y'][TEST,a].mean(-1)
 out=[]
 for k,arm in enumerate(ARMS):
  x,s1,s2,n1,n2=effects[k]
  out.append(dict(pair=i,seed=seeds[j],arm=arm,original=x,same_operation=s1,same_material=s2,other_material=n1,cross_domain=n2,item_specific=x-s1,material_specific=s2-n1,transfer_delta=success[k,1]-success[k,0],masked_delta=success[k,2]-success[k,1]))
 return out,r['model']
def main(n,ns):
 global DATA,Y,SK,VM,TEST
 DATA=load();VM=get(HOME/'interventions.npz')
 SK=keyskill(DATA);TEST=ids(DATA['p']==3)
 Y=np.c_[DATA['y'],np.log1p(DATA['paid'].sum(-1)/SCALE)/np.log(4097)].astype('f')
 Y[DATA['p']!=0]=np.nan
 expected=np.load(HOME/'paired.npz')['hash60']
 matches=0
 out=[]
 assert 1<=n<=800 and 1<=ns<=5
 jobs=list(itertools.product(range(n),range(ns)))
 with mp.get_context('fork').Pool(WORKERS) as pool:
  for (i,j),(rows0,digests) in zip(jobs,pool.imap(job,jobs)):
   out.extend(rows0)
   matches+=int(np.sum(np.array([int(v[:15],16) for v in digests.ravel()],dtype='uint64').reshape(digests.shape)==expected[j,i]))
   if not (i*ns+j)%20:print('completed',i*ns+j+1,'/',len(jobs),flush=True)
   write(P/f'params-{i}-{j}.npz',dict(digests=digests))
 write(T/'interventions.csv',out)
 write(T/'match.json',dict(matched=matches,expected=12*len(jobs)))
 print('Parameter fingerprint matches:',matches,'/',12*len(jobs))
 if matches!=12*len(jobs):raise SystemExit('Numerical drift in parameter fingerprints. Compare predictions and environment.')
if __name__=='__main__':main(int(sys.argv[1]),int(sys.argv[2]))
