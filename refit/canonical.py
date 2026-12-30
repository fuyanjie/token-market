import os,sys,subprocess,time,hashlib,json,concurrent.futures
from pathlib import Path
root=Path.cwd();repo=Path(__file__).resolve().parents[1]
(root/'tables').mkdir(exist_ok=True)
out=root/'private/cpu'
out.mkdir(exist_ok=True,parents=True)
def run(i):
 first=i*10;last=first+10;dest=out/str(first)
 if dest.exists():raise FileExistsError(dest)
 t=time.time()
 with (out/(str(first)+'.log')).open('x')as log:
  subprocess.run([sys.executable,'-I','-B','ten_pass.py','--base',str(root/'bank'),'--start',str(first),'--stop',str(last),'--seeds','5','--out',str(dest)],cwd=repo,check=True,stdout=log,stderr=subprocess.STDOUT)
 tab=dest/'pairs.csv';assert len(tab.read_text().splitlines())==901
 print('complete',first,last,round(time.time()-t,1),hashlib.sha256(tab.read_bytes()).hexdigest(),flush=True)
 return str(tab)
with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get('TM_CPUS','1'))) as pool:
 paths=list(pool.map(run,range(80)))
subprocess.run([sys.executable,'-I','-B','ten_pass.py','--merge',*paths,'--out',str(root/'tables/cpu.csv')],cwd=repo,check=True)
