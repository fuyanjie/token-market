from pathlib import Path
if not __debug__:raise RuntimeError('Enable runtime checks')
import numpy as np,sys,json,csv,itertools,hashlib,time
from collections import defaultdict
R=Path.cwd();(R/'tables').mkdir(exist_ok=True);(R/'qa').mkdir(exist_ok=True); S=Path(__file__).resolve().parents[1];sys.path.insert(0,str(S))
import ten_pass as tp
c=tp.c;d=c.load();pr=c.get(c.HOME/'interventions.npz')
ev=np.flatnonzero(d['p']>=3)
n=int(sys.argv[1]);assert n in [4,800]
archive=c.rows(S/'data/buyer_order_means.csv')
signed=set();seen=set();runtime=[]
values=defaultdict(list)
panels={'id':ev*0==0,'source':ev*0==0,'combo':ev*0==0,'all':ev*0==0}
for p,tag in enumerate(['id','source','combo'],3):panels[tag]=d['p'][ev]==p
headers=list(c.rows(R/'ref/pairs.csv')[0]);smoke=c.rows(R/'ref/pairs.csv')
prefix='pilot' if n==4 else 'full'
for i in range(n):
 p=R/'private/fits'/f'{i}.npz';r=json.loads(p.with_suffix('.json').read_text())
 assert c.sha(p)==r['sha']
 v=c.get(p);assert int(v['pair'])==i and str(v['sig'])==r['sig'] and r['device']==i%4
 runtime.append(r['seconds']);signed.add(r['sig']);assert len(signed)==1
 a=pr['base'][i];idx=pr['read'][i];h=pr['slot'][i]
 assert not np.isin(d['wide'][np.delete(a,h)],d['wide'][np.r_[a[h],idx]]).any()
 seq=np.stack([list(tp.schedules(d['d'][a],sd,(int(pr['orient'][i])+j)%8).values()) for j,sd in enumerate(c.seeds)],axis=1).reshape(15,800,40)
 assert c.hx(seq)==str(v['seq'])
 assert v['hit'].shape==(90,4400) and np.isin(v['hit'],[0,1]).all()
 assert np.isfinite(v['fee']).all() and v['fee'].min()>=0 and v['fee'].max()<=1000.00001
 assert (v['calls']<=3).all()
 for k,(tag,sd,arch,buyer) in enumerate(v['label'].tolist()):
  key=i,sd,tag,arch,buyer;assert key not in seen;seen.add(key)
  nc=13 if buyer=='Solo' else 30
  if nc==13:assert v['calls'][k].max()<=1
  e=v['q'][k,:,:,:nc].astype('d')-d['y'][idx,:nc]
  mse=(e*e).mean(2);common=e.mean(2)**2;rel=e.var(2)
  assert np.allclose(common+rel,mse)
  def dd(x):return x[0,0]-x[1,0]-x[0,1]+x[1,1]
  row=[*key,dd(mse),dd(common),dd(rel),*[v['hit'][k,j].mean()*100 for j in panels.values()],v['fee'][k].mean()]
  values[arch,buyer,tag].append(row)
expected=set(itertools.product(range(n),map(str,c.seeds),'MCT',['Neural','Hybrid','Ensemble'],['Solo','Dynamic']))
assert seen==expected
def write(name,keys,lines):
 with open('tables/'+prefix+'_'+name+'.csv','w') as f:
  w=csv.writer(f);w.writerow(keys);w.writerows(lines)
delta=[]
for e in smoke:
 row=values[e['arch'],e['buyer'],e['schedule']][0]
 assert row[0]==0 and row[1]==e['seed']
 delta.append(np.abs(np.array(row[5:])-np.array([float(e[s]) for s in headers[5:]])))
print('pilot Max abs delta vs CPU',np.max(delta,0),flush=True)
means=[];seeds=[]
for (a,b,t),vs in sorted(values.items()):
 ar=np.array([r[5:]for r in vs])
 means.append([t,a,b,*ar.mean(0)])
 for j,seed in enumerate(c.seeds):
  assert all(int(r[1])==seed for r in vs[j::5])
  seeds.append([t,a,b,seed,*ar[j::5].mean(0)])
write('means',headers[2:],means);write('seeds',headers[2:5]+['seed']+headers[5:],seeds)
if n==800:
 out=R/'private/complete.csv'
 with out.open('w')as f:
  w=csv.writer(f);w.writerow(headers)
  for rows in values.values():w.writerows(rows)
 merged=R/'private/github-merge.csv'
 assert not merged.exists()
 tp.summarize([out],merged)
 assert np.allclose(np.array([r[3:] for r in means]),np.array([[float(s[a])for a in headers[5:]]for s in sorted(c.rows(merged),key=lambda s:(s["arch"],s["buyer"],s["schedule"]))]))
 diffs=[]
 for tag,arch,buyer,*row in means:
  for col,x in zip(headers[5:],row):
   metric,panel=col.split('_') if '_'in col else (col,'memory')
   old,=[float(r[tag])for r in archive if [r['arch'],r['buyer'],r['metric'],r['panel']]==[arch,buyer,metric,panel]]
   diffs.append([tag,arch,buyer,col,x,old,x-old])
 write('diff',['schedule','architecture','buyer','metric','rerun','published','difference'],diffs)
 print('max differences',{k:max(abs(r[-1])for r in diffs if r[3]==k)for k in headers[5:]})
c.write(R/'qa'/(prefix+'.json'),dict(n=n,rows=len(seen),signature=list(signed)[0],cpu_gpu_max=np.max(delta,0),elapsed_sum=sum(runtime),median=np.median(runtime)))
