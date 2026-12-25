from decide import *
def choose(d,ix,models,z,v,cap=1000,mode='adaptive',pre=None,allow=None,parallel=False,restrict=None,check=False):
 nm,price,sm,sl,kind=v;menu=restrict or 'multi'
 solo=propose(models[sm][ix],S if allow is None else np.intersect1d(S,allow),sl,cap)
 if kind=='solo':return assess(d,ix,solo,cap,prebook=pre,parallel=parallel)
 a,b=proposal(models[nm],z,ix,solo,price,cap,menu,kind,allow)
 act=np.where(b>0.,a,solo)
 if mode=='off':act=solo;mode='none'
 r=assess(d,ix,act,cap,z,models[nm],mode,price,0.,pre,parallel,allow)
 if check:
  shadow=assess(d,ix,solo,cap,prebook=pre,parallel=parallel)
  assert all(np.array_equal(r[k],shadow[k])for k in r)
 return r
def liter(seed,ix,models,ef,z,d,cap,pre,full=True):
 for k,v in ef.items():
  if k.startswith(('CARL_','Mas_')):yield k,assess(d,ix,v[ix],cap,prebook=pre)
 for price in [.01,.025,.05,.1,.15,.25,.5,.75,1.]:
  for name in (['Stack','Trees','Blend','Ridge'] if full else ['Stack']):
   yield 'Cascade_'+name+'_'+str(price),cascade(d,ix,models[name],z,cap,price,pre)
def linemodel(x):
 return [x['model'],float(x['price']),x['base'],float(x['sl']),x['kind']]
