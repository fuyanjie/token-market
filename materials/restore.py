"""Join a lawful local cache to verified questions. Never infer or substitute missing outputs."""
import argparse,csv,json,hashlib,gzip,os,tempfile,shutil
from pathlib import Path
def digest(b):return hashlib.sha256(b).hexdigest()
def main():
 if not __debug__:raise SystemExit('Do not disable validation')
 os.umask(0o077)
 p=argparse.ArgumentParser()
 p.add_argument('--public-only',action='store_true',help='Check the twelve bundled sources without any downloads')
 p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
 p.add_argument('--recovered',type=Path,default=Path('rebuilt'))
 p.add_argument('--cache',type=Path,help='Authorized original .jsonl.gz reply packs only')
 p.add_argument('--out',type=Path,default=Path('joined'))
 a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
 result=[];ids=set();total=0
 for src in csv.DictReader((a.root/'manifest.csv').open()):
  s=src['source'];assert Path(s).name==s and s not in ('','.','..')
  if a.public_only and src['mode']!='direct':continue
  prefix=a.root/s.replace(" ","_") if src['mode']=='direct' else a.recovered/s
  for key in ('questions','labels'):
   path=prefix/(key+'.jsonl')
   if digest(path.read_bytes())!=src[key]:raise ValueError('missing or mismatched '+str(path))
  q=[x['index']for x in map(json.loads,(prefix/'questions.jsonl').open())]
  assert q==[x['index']for x in map(json.loads,(prefix/'labels.jsonl').open())]
  assert len(q)==len(set(q))==int(src['tasks']) and not ids.intersection(q)
  ids.update(q)
  f=a.cache/(s+'.jsonl.gz') if a.cache else a.root/s.replace(" ","_")/'responses.jsonl.gz'
  count=0
  if f.is_file():
   with gzip.open(f,'rb')as z:data=z.read()
   if digest(data)!=src['archive' if a.cache else 'candidate']:raise ValueError('wrong response archive '+s)
   group=set()
   for item in map(json.loads,data.splitlines()):
    assert item['index'] not in group;group.add(item['index'])
    count+=len(item['replies'])
   assert set(q)==group and count==int(src['all' if a.cache else 'available'])
   if a.cache:
    target=a.out/f.name
    if target.exists():
     with gzip.open(target,'rb')as gz:assert digest(gz.read())==src['archive']
    else:shutil.copyfile(f,target)
  elif a.cache or int(src['available']):raise FileNotFoundError(f)
  total+=count
  result.append(dict(source=s,tasks=len(q),replies=count,missing=len(q)*43-count))
 if a.public_only:
  assert len(ids)==10012 and ids<=set(range(14400)) and total==(430516 if a.cache else 430362)
 elif ids!=set(range(14400)):raise ValueError('Missing tasks')
 if a.cache and not a.public_only:assert total==619200
 print('Verified',len(ids),'questions and labels,',total,'of 619200 historical replies.')
 (a.out/'coverage.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
