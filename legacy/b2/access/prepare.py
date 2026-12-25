"""Download on request only. Keep inputs outside a checkout. Never execute remote dataset code."""
import argparse,csv,hashlib,json,os,subprocess,tarfile,tempfile,zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent
SPEC=json.loads((BASE/'sources.json').read_text())
def require(cond,msg):
    if not cond: raise ValueError(msg)

def inspect_file(p,f):
    with p.open('rb') as s:
        first=s.read(200).lstrip().lower()
    require(first and not first.startswith((b'<',b'version https://git-lfs')), 'Not a data file')
    if f.get('git_blob'):
        blob=hashlib.sha1(b'blob %d\0'%p.stat().st_size+p.read_bytes()).hexdigest()
        require(blob==f['git_blob'],'Git blob mismatch')
    if p.name.endswith('.parquet'):
        with p.open('rb') as s:
            s.seek(-4,2)
            require(first.startswith(b'par1') and s.read()==b'PAR1','Parquet signature')
        return {'format':'parquet','check':'signature only'}
    if p.name.endswith('.json'):
        data=json.loads(p.read_bytes())
        require(isinstance(data,list) and data and isinstance(data[0],dict),'JSON rows')
        return {'records':len(data)}
    if p.name.endswith('.jsonl'):
        with p.open() as s:
            n=0
            for line in s:
                require(isinstance(json.loads(line),dict),'JSON Lines')
                n+=1
        require(n,'No rows')
        return {'records':n}
    if p.name.endswith('.csv'):
        with p.open(encoding='utf-8-sig',newline='') as s:
            rows=csv.reader(s)
            require(len(next(rows))>=3,'CSV header')
            n=sum(1 for _ in rows)
        require(n,'No rows')
        return {'records':n}
    if p.name.endswith('.zip'):
        with zipfile.ZipFile(p) as z:
            entries={Path(i).name for i in z.namelist()}
        require({'musique_ans_v1.0_train.jsonl','musique_ans_v1.0_dev.jsonl'}<=entries,'MuSiQue split names')
    else:
        with tarfile.open(p,'r:*') as t:
            entries={Path(i.name).name for i in t if i.isfile()}
        needed={'train.jsonl','dev.jsonl','train.tables.jsonl','dev.tables.jsonl'} if p.name.endswith('.bz2') else {'qasper-train-v0.3.json','qasper-dev-v0.3.json'}
        require(needed<=entries,'Archive split names')
    return {'members':len(entries),'check':'archive inventory only'}

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as s:
        for chunk in iter(lambda:s.read(1048576),b''):h.update(chunk)
    return h.hexdigest()

def build(key,root):
    rec=SPEC[key]
    require(rec['kind']=='source','Not a task source')
    files={}
    for f in rec['files']:
        p=root/key/f['name']
        require(p.is_file() and not p.is_symlink(),str(p))
        files[p.name]=dict(inspect_file(p,f),bytes=p.stat().st_size,sha256=digest(p))
    result=dict(source=rec['upstream'],revision=rec['revision'],terms=rec['terms'],files=files)
    out=root/key/'inventory.json'
    text=json.dumps(result,indent=2)+'\n'
    if out.exists():
        require(out.read_text()==text,'Inventory has changed')
    else:
        with out.open('x') as s:s.write(text)
    return result

def fetch(key,root):
    r=SPEC[key]
    require(r['mode']=='fetch','Use the named official link and import the archive locally')
    dest=root/key
    dest.mkdir(parents=True,exist_ok=True)
    for f in r['files']:
        p=dest/f['name']
        if p.exists():
            inspect_file(p,f)
            continue
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            q=Path(tmp)/p.name
            subprocess.run(['curl','-q','--fail','--location','--proto','=https','--proto-redir','=https','--max-time','1800','--output',str(q),f['url']],check=True)
            inspect_file(q,f)
            os.link(q,p)
    return build(key,root)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['plan','fetch','build','model'])
    parser.add_argument('key',nargs='?',choices=sorted(SPEC))
    parser.add_argument('--root',type=Path)
    parser.add_argument('--accepted',action='store_true',help='You already checked the terms and have access')
    a=parser.parse_args()
    if a.action=='plan':
        print(json.dumps(SPEC[a.key] if a.key else SPEC,indent=2))
        return
    require(a.root and a.key and a.accepted,'Specify key, --root and --accepted after checking rights')
    root=a.root.resolve()
    require(not root.is_relative_to(BASE.parent) and not (root/a.key).is_symlink(),'Use a separate data directory')
    if a.action=='model':
        r=SPEC[a.key]
        require(r['kind']=='model','Expected model')
        dst=root/a.key
        require(not dst.exists(),'Use a new model directory')
        subprocess.run(['hf','download',r['upstream'].split('huggingface.co/')[1],'--revision',r['revision'],'--local-dir',str(dst)],check=True)
    else:
        print(json.dumps((fetch if a.action=='fetch' else build)(a.key,root),indent=2))
if __name__=='__main__': main()
