from develop import *
def evaluate(sd):
 d=DATA;z=Z;ix=panel(d,'all');fv=bank(sd);ef=extfile(sd);pre=accfee(d,ix);out={}
 for k,s in spec['frozen'].items():
  if 'action' in s:r=assess(d,ix,np.full(len(ix),I[s['action']]),1000,prebook=pre)
  elif 'model' in s:r=choose(d,ix,fv,z,linemodel(s),pre=pre)
  elif k=='Cascade':
   _,name,price=s['method'].split('_')
   r=cascade(d,ix,fv[name],z,1000,float(price),pre)
  else:r=assess(d,ix,ef[s['method']][ix],1000,prebook=pre)
  out['MasRouter' if k=='Mas' else k]=r
 result=[]
 for name,r in out.items():
  for view,mask in [('all',np.ones(len(ix),bool))]+[(parts[j],d['p'][ix]==j) for j in (3,4,5)]:
   result.append(dict(seed=sd,policy=name,panel=view,open=int(mask.sum()),correct=int(r['y'][mask].sum()),bills=int(r['calls'][mask].sum()),amount=float(r['fee'][mask].sum()),done=int(r['done'][mask].sum())))
 write(P/f'policies-{sd}.npz',dict(names=list(out),**{k:np.stack([v[k]for v in out.values()])for k in next(iter(out.values()))}),zip=True)
 return result
if __name__=='__main__':
 DATA=load(True);Z=postbank()
 with mp.get_context('fork').Pool(WORKERS) as pool:res=list(itertools.chain.from_iterable(pool.map(evaluate,seeds)))
 write(T/'buyer_results.csv',res)
 refs={(int(x['seed']),x['policy']):x for x in rows(HOME.parent/'data/buyers.csv')}
 diffs=[]
 for r in res:
  if r['panel']!='all':continue
  ref=refs[r['seed'],r['policy']]
  for k in ('correct','amount','bills'):
   if abs(float(ref[k])-r[k])>1e-5:diffs.append(dict(seed=r['seed'],method=r['policy'],field=k,delta=r[k]-float(ref[k])))
 print('Compared 50 rows. Deviations:',len(diffs),diffs[:5])
 write(T/'deviations.json',diffs)
 if diffs:sys.exit(2)
