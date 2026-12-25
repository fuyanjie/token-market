from buyer_base import *
import multiprocessing as mp
HOME=Path(__file__).resolve().parents[1]/'open'
P=Path(os.environ.get('TM_RUN','.')).resolve()
T=P/'tables'
spec=read(HOME/'spec.json')
O=spec['order']
BOOK=spec['menu']
ROLES=spec['roles']
ROT=np.array(spec['rot'])
SCALE=10**9
seeds=spec['seeds']
parts=['fit','dev','cal','id','source','combo']
CAP=np.array(spec['cap'])
WORKERS=int(os.getenv('TM_WORKERS','2'))
def enter(key):print(key,flush=True)
def leave(**kw):print(kw,flush=True)
def load(extended=False):return {**get(HOME/'context.npz'),**get(HOME/'engine.npz')}
RS={o:i for i,o in enumerate(ROLES)};ORD=[list(map(RS.get,BOOK[o])) for o in O]
I={o:j for j,o in enumerate(O)};J=np.array([RS[o] for o in O])
N=len(O);ONE=13;S=np.arange(ONE);ALL=np.arange(N);NEW=np.arange(ONE,N);PATH=np.array([i for i,o in enumerate(O) if o[0] in 'YFGJ']);FOLLOW=np.setdiff1d(NEW,PATH)
totcaps=np.array([sum(CAP[a]) for a in ORD])
assert len(O)==30 and len(PATH)==12 and len(FOLLOW)==5 and len(S)==sum(len(BOOK[o])==1 for o in O)
def pick(arr,j):return arr[np.arange(len(j)),j]
def weights(part,cluster):
 u,z,c=np.unique(cluster,return_inverse=True,return_counts=True)
 return (1/c[z])/len(u)
def panel(d,name):return ids(d['p']>=3) if name=='all' else ids(d['p']==parts.index(name))
def accfee(d,ix,cap=1000,parallel=False):
 # Reserve each atomic request, refund unused immediately. F/J also separately test simultaneous escrow.
 c=int(cap*SCALE);r=d['reserve'][ix];a=d['paid'][ix]
 if parallel:
  r=r.copy();tt=np.where(np.array([len(v)==3 and O[k][0] in 'JF' for k,v in enumerate(ORD)]))[0]
  r[:,tt,0]+=r[:,tt,1]
 buy=np.logical_and.accumulate(r+np.cumsum(a,axis=-1)-a<=c,axis=-1)&(a>0)
 fee=(a*buy).sum(-1);cnt=buy.sum(-1);done=cnt==np.array(list(map(len,ORD)))
 y=np.where(done,d['y'][ix],0);z=done.copy()
 for j in FOLLOW:
  fb=(cnt[:,j]>0)&~done[:,j];y[fb,j]=d['y'][ix[fb],int(O[j][1])-1];z[fb,j]=True
 assert np.all(fee<=c)
 return y,fee/SCALE,cnt,z
