"""Rebuild only the registered train-source excerpts. No test split, token or remote upload."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from generator import *
import argparse,tarfile,subprocess,os,tempfile,shutil
from pathlib import Path
SOURCES={
'TabMWP':('63e57d9a212740f080d4e08657d7aeda3d9f95b26c74a1bdfd9c576846d9b828','https://raw.githubusercontent.com/lupantech/PromptPG/5a1a52214521590b075f545b76a4f5ce666345e3/data/tabmwp/problems_train.json'),
'SciQ':('19644360954006d06e9ad3df07bddb34f8535c081b831d48f604603c713ac167','https://huggingface.co/datasets/allenai/sciq/resolve/2c94ad3e1aafab77146f384e23536f97a4849815/data/train-00000-of-00001.parquet'),
'SciFact':('11c621288d41ac144d29b13b0f8503b3820b7d6e8b1f6ff24dff335c196d76be','https://scifact.s3-us-west-2.amazonaws.com/release/latest/data.tar.gz')}
def fetch(s,cache,offline):
 h,url=SOURCES[s]
 for p in (cache/(s+'.verified'),cache/s,cache/h):
  if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==h:return p
 if offline:raise ValueError('missing matching source '+s+' sha256='+h)
 cache.mkdir(exist_ok=True,parents=True)
 with tempfile.NamedTemporaryFile(dir=cache,delete=False) as f:temp=Path(f.name)
 try:
  subprocess.run(['curl','-q','-fsSL','--proto','=https','--retry','3','--retry-all-errors','--max-time','180','--max-filesize','100000000','-o',str(temp),url],check=True)
  if hashlib.sha256(temp.read_bytes()).hexdigest()!=h:raise ValueError('upstream digest changed: '+s)
  temp.replace(cache/h);return cache/h
 finally:temp.unlink(missing_ok=True)
def adapter(s,path):
 if s=='SciQ':
  import pyarrow.parquet as pq
  data=pq.ParquetFile(path).read(columns=['support','question','correct_answer','distractor1','distractor2','distractor3']).to_pylist()
 elif s=='TabMWP':data=list(json.loads(path.read_bytes()).values())
 else:
  with tarfile.open(path,'r:gz') as tar:
   data={x['doc_id']:x for x in map(json.loads,tar.extractfile('data/corpus.jsonl'))}
   claims={x['id']:x for x in map(json.loads,tar.extractfile('data/claims_train.jsonl'))}
 def parse_record(m):
  i=m['origin'][1];row=data[i];n=None
  if s=='SciQ':
   b=dict(text=clean(row['support']))
   if m['native']:n=dict(form='choice',q=clean(row['question']),opts=[row[v] for v in ('correct_answer','distractor1','distractor2','distractor3')],correct=row['correct_answer'])
  elif s=='TabMWP':
   assert row['split']=='train'
   table=[list(map(clean,t.split('|')))for t in row['table'].strip().splitlines()]
   ix=m['column'];flag=m['percentage'];header=table[0]
   vs=[[num,clean(line[0])[:80] if ix else '',str(z[0])]for num,line in enumerate(table[1:],1) if ix<len(line) and (z:=numeral(line[ix])) is not None and z[1]==flag]
   b=dict(field=clean(header[ix])[:70] if ix<len(header) else '',column=ix,percentage=flag,rows=vs)
   if m['native']:n=dict(form='table',q=row['question'],table=row['table'],title=row.get('table_title')or'',correct=str(row['answer']))
  else:
   k,length=m['origin'][2:];b=dict(text=clean(' '.join(row['abstract'][k:k+length])))
   if m['native']:
    q=claims[m['claim']];e=next(x for x in q['evidence'][str(i)] if x['sentences']==m['indices'])
    n=dict(form='stance',q=clean(q['claim']),indices=e['sentences'],correct=e['label'],key=m['claim'])
  return dict(id=m['id'],source=s,domain=m['domain'],body=b,native=n)
 return parse_record
def main():
 if not __debug__:raise SystemExit('Do not disable assertions')
 os.umask(0o077)
 p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,default=Path('raw'))
 p.add_argument('--recipes',type=Path,default=Path(__file__).with_name('recipes.jsonl'));p.add_argument('--out',type=Path,default=Path('rebuilt'))
 p.add_argument('--offline',action='store_true');p.add_argument('--source',choices=list(SOURCES),action='append')
 p.add_argument('--noncommercial-research',action='store_true',required=True)
 a=p.parse_args();ms=list(map(json.loads,a.recipes.open()));assert len(ms)==1097
 assert len({i for m in ms for i,_,_ in m['keys']})==4388
 a.out.mkdir(parents=True,exist_ok=True);failed=[]
 for s in a.source or SOURCES:
  try:
   transform=adapter(s,fetch(s,a.cache,a.offline));questions=[];labels=[]
   for m in ms:
    if m['source']!=s:continue
    r=transform(m);body,data=fixed_material(r)
    for slot,(i,u,h) in enumerate(m['keys']):
     q,y=menu_item(r,m['f'],m['p']==5,body,data,slot)
     assert q['u']==u and sig(y)==h
     questions.append(j(dict(index=i,prompt=q['raw'])));labels.append(j(dict(index=i,**y)))
   assert len(questions)=={'TabMWP':1088,'SciQ':1652,'SciFact':1648}[s]
   dest=a.out/s
   for name,vals in [('questions',questions),('labels',labels)]:
    file=dest/(name+'.jsonl');dest.mkdir(exist_ok=True)
    encoded=('\n'.join(vals)+'\n').encode()
    if file.exists():assert file.read_bytes()==encoded
    else:
     with file.open('xb')as f:f.write(encoded)
   print(s,len(labels),'verified')
  except Exception as e:
   failed.append(s);print(s,type(e).__name__,'unverified. Check upstream access, dependencies and SHA256.')
 if failed:raise SystemExit(1)
if __name__=='__main__':main()
