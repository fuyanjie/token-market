"""Official alternatives for the exact training split. Requires a matching SHA-256."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
import sys
def official(s,out):
 out.mkdir(exist_ok=True,parents=True)
 h,primary=SOURCES[s]
 opts={'SciQ':[primary+'?download=true',primary.replace('2c94ad3e1aafab77146f384e23536f97a4849815','main')+'?download=true'],
 'TabMWP':['https://api.github.com/repos/lupantech/PromptPG/git/blobs/bebca41ffd8124b196781ecd2ee36488961e0d0a',primary.replace('5a1a52214521590b075f545b76a4f5ce666345e3','main')]}
 for n,url in enumerate(opts[s]):
  p=out/(s+'.part')
  res=subprocess.run(['curl','-q','-fsSL','--http1.1','--proto','=https','--connect-timeout','15','--max-time','120','--max-filesize','30000000','-H','Accept: application/vnd.github.raw+json' if s=='TabMWP' and not n else 'Accept: */*','-o',str(p),url])
  if not res.returncode and hashlib.sha256(p.read_bytes()).hexdigest()==h:
   p.replace(out/h);print(s,n,'verified');return
  p.unlink(missing_ok=True)
 raise SystemExit('No exact online match. Supply the verified upstream training file in --cache.')
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('source',choices=['SciQ','TabMWP'])
 p.add_argument('cache',type=Path)
 p.add_argument('--noncommercial-research',action='store_true',required=True)
 a=p.parse_args();official(a.source,a.cache)
