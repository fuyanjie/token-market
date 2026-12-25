"""Common arithmetic, immutable data references and isolated job accounting."""
from pathlib import Path
import numpy as np
import sys,os,json,time,hashlib,math,random,datetime,csv,itertools,collections
from collections import Counter,defaultdict
from time import perf_counter,process_time
def read(f):return json.loads(Path(f).read_bytes())
def rows(f):return list(csv.DictReader(Path(f).open(encoding='utf-8-sig')))
def cast(v):
 if isinstance(v,Path):return str(v)
 if isinstance(v,set):return sorted(v)
 if isinstance(v,np.generic):return v.item()
 return v.tolist()
def canon(a):return json.dumps(a,default=cast,separators=(',',':'),ensure_ascii=False,sort_keys=True,allow_nan=False)
def H(a):return hashlib.sha256(canon(a).encode()).hexdigest()
def sha(f):
 h=hashlib.sha256()
 with Path(f).open('rb') as i:
  for b in iter(lambda:i.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def hx(*args):
 h=hashlib.sha256()
 for a in args:
  a=np.asarray(a);assert not a.dtype.hasobject
  h.update(canon([a.shape,str(a.dtype)]).encode());h.update(a.tobytes())
 return h.hexdigest()
def write(f,v,zip=False):
 f=Path(f);f.parent.mkdir(exist_ok=True,parents=True)
 tmp=f.with_name('.'+f.name+'.tmp-'+str(os.getpid()))
 if f.suffix=='.npz':
  assert all(not np.asarray(t).dtype.hasobject for t in v.values())
  with tmp.open('wb') as g:(np.savez_compressed if zip else np.savez)(g,**v)
 elif f.suffix=='.csv':
  v=list(v)
  with tmp.open('w',newline='',encoding='utf-8') as g:
   key=list(dict.fromkeys(k for r in v for k in r))
   w=csv.DictWriter(g,fieldnames=key,lineterminator='\n');w.writeheader();w.writerows(v)
 elif f.suffix=='.json':tmp.write_text(canon(v)+'\n')
 else:tmp.write_text(v)
 os.replace(tmp,f)
def get(f,keys=None):
 with np.load(f,allow_pickle=False) as z:return {k:z[k] for k in (z.files if keys is None else keys)}
def ids(x):return np.flatnonzero(x)
def rng(s,t):return np.random.default_rng(int(H([int(s),t])[:16],16))
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
