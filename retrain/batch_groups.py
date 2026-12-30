from core import *
plan={"common":["S2"],"oriented":["T7"],"full":["T7"]}
pfix=lambda k:k.split(".")[0]
def multi(a):
 a=np.ascontiguousarray(a,'i')
 return hx(np.sort(a.view('V'+str(4*a.shape[-1])).ravel()))
def replay(seq,o):
 # Hold back 10% of all pure batches. Keep first encounters and step count.
 n=len(seq[0]);b=int(round(8*n*.1));out=[];tail=[]
 for j,k in enumerate(o):
  m=b//7+int(j<b%7) if j<7 else 0
  a=seq[k][:n-m];skip=n//8;assert len(a)>=skip
  mix=defaultdict(list)
  for i,v in enumerate(tail):mix[skip+(i+1)*(len(a)-skip)//(len(tail)+1)].append(v)
  for i,v in enumerate(a):out.extend(mix[i]);out.append(v)
  tail=seq[k][n-m:]
 assert not len(tail)and len(out)==8*n
 return np.array(out,dtype='i')
def grouped(dom,seed,rotations=range(8),want=None):
 n=len(dom);m=n//8;B=40;r=m//40;F=r*8
 assert n in (3200,8000)and np.array_equal(np.bincount(dom),np.full(8,m))
 parts=np.array([[rng(seed,'perm.%d.%d'%(k,e)).permutation(ids(dom==k))for e in range(8)]for k in range(8)],dtype='i').reshape(8,F,B)
 def weave(k,o):return parts[o].reshape(8,-1,k,B).transpose(1,0,2,3).reshape(-1,B).copy()
 s2=parts.reshape(8,-1).T.reshape(-1,B).copy()
 s1=np.array([rng(seed,f'S1.{e}').permutation(n)for e in range(8)],'i').reshape(-1,B)
 s4=np.vstack([parts[rng(seed,f'round.{i}').permutation(8),i]for i in range(F)])
 z=dict(S1=s1,S2=s2,S3=rng(seed,'pure').permutation(parts.reshape(-1,B)),S4=s4)
 if want is None:want=plan['oriented']if n==3200 else plan['full']
 for no in rotations:
  o=ROT[no];tag='.'+str(no)
  for k in [1,2,5,10,20,40]:
   if f'K{k}'in want:z[f'K{k}'+tag]=weave(k,o)
  z['S6'+tag]=weave(F,o)
  if 'Prev'in want:z['Prev'+tag]=weave(F,np.r_[o[-2::-1],o[-1]])
  for l in [2,4,6,7]:
   if 'T'+str(l)not in want and l!=7:continue
   pre=parts[o,:l*r].reshape(-1,B);mix=s2[l*F:]
   t=str(l)+tag;z['T'+t]=np.concatenate([pre,mix]);z['V'+t]=np.concatenate([mix,pre])
   mask=np.zeros(len(s2),bool)
   mask[np.arange(len(mix))+np.floor((np.arange(len(mix))+.5)*len(pre)/len(mix)).astype(int)]=True
   v=np.empty_like(s2);v[mask]=mix;v[~mask]=pre;z['Z'+t]=v
   if l==7:
    z['I7'+tag]=np.concatenate([pre,s4[l*F:]])
    z['ShortMix'+tag]=np.concatenate([weave(1,o)[:l*F],mix])
  z['R10'+tag]=replay(parts,o)
 return {k:v for k,v in z.items()if pfix(k)in set(want)|set(plan['common'])}
