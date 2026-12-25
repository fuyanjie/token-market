from hard_first import run,ProcessPoolExecutor,csv,gzip
from pathlib import Path
def job(seed):
 return run((seed,None,None,True),arithmetic_panel=True,warnings_only=True)[:3]
if __name__=='__main__':
 with ProcessPoolExecutor(8) as ex:
  for b in (63000,64000,65000):
   p=Path('results/warning_order')/str(b);p.mkdir(parents=True,exist_ok=True)
   out=list(ex.map(job,range(b,b+20)))
   for j,name in enumerate(('markets','orders','delivered')):
    with gzip.open(p/(name+'.csv.gz'),'wt') as f:
     w=csv.DictWriter(f,out[0][j][0].keys());w.writeheader()
     for a in out:w.writerows(a[j])
   print(b,flush=True)
