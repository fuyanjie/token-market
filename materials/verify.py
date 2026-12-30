"""Recompute grades from the distributed answers and validate the public reply subset."""
import csv,gzip,hashlib,json,sys,re,argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from generator import grade,sig,TASK_KEY
import real

def score(op,text,label):
    if op[0] in 'PH':
        lines=re.findall(r'(?im)^\s*FINAL\s*:\s*(.+?)\s*$',text)
        if len(lines)==1 and text.rstrip().endswith(lines[0]):
            text=lines[0]
    return grade(text,label)[0]

def check(rebuilt=None,cache=None):
    if not __debug__: raise RuntimeError("Run without optimization")
    if cache and not rebuilt: raise ValueError("Provide the locally rebuilt sources too")
    data=real.data()
    roles=set(sum(real.book.values(),[]))
    ids=set()
    seen=set()
    graded=used=eligible=0
    for src in csv.DictReader((HERE/'manifest.csv').open()):
        s=src['source']
        assert s and s not in ('.','..') and Path(s).name==s
        direct=src['mode']=='direct'
        if not direct and not rebuilt: continue
        folder=HERE/s.replace(' ','_') if direct else rebuilt/s
        def load(key):
            raw=(folder/(key+'.jsonl')).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==src[key]
            return map(json.loads,raw.splitlines())
        labels={r['index']:r for r in load('labels')}
        assert len(labels)==int(src['tasks'])
        for q in load('questions'):
            i=q['index']
            assert i not in ids and 0<=i<14400
            ids.add(i)
            assert labels[i]['u']==sig([TASK_KEY,q['prompt']])
            assert labels[i]['body']==sig(q['prompt'].rsplit('\n\nRequest: ',1)[0])
        if not cache and not direct: continue
        f=cache/(s+'.jsonl.gz') if cache else folder/'responses.jsonl.gz'
        with gzip.open(f,'rb') as stream:raw=stream.read()
        assert hashlib.sha256(raw).hexdigest()==src['archive' if cache else 'candidate']
        for row in map(json.loads,raw.splitlines()):
            i=row['index'];assert i not in seen and i in ids
            seen.add(i)
            label=labels.pop(i)
            replies=row['replies']
            assert roles-set(replies)==set(row.get('withheld',[])) and set(replies)<=roles
            for op,(text,reason,n,out) in replies.items():
                a=real.roles[op]
                assert n==data['inputs'][i,a] and out==data['outputs'][i,a]
                assert reason in ('length','stop')
                used+=1
                if op in real.book:
                    assert score(op,text,label)==data['y'][i,real.keys.index(op)]
                    graded+=1
                    eligible+=int(all(k in replies for k in real.book[op]))
        assert not labels
    assert len(ids)==(14400 if rebuilt else 10012)
    assert used==(619200 if cache else 430362)
    if cache: assert graded==eligible==432000
    return dict(tasks=len(ids),replies=used,terminal_grades=graded,complete_paths=eligible)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--rebuilt',type=Path)
    p.add_argument('--cache',type=Path,help='Authorized full original response files')
    a=p.parse_args()
    print(json.dumps(check(a.rebuilt,a.cache)))
