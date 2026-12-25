"""Read-only check against the original service file registry, without loading weights."""
import csv, sys
from prepare import BASE,Path,digest,require
def check(key,path):
    with (BASE/'registry.csv').open() as f:
        records=[r for r in csv.DictReader(f) if r['service']==key]
    require(records,'Unknown service or no matching historical registry')
    failures=[]
    for r in records:
        p=path/r['filename']
        if not p.is_file(): reason='missing'
        elif p.stat().st_size!=int(r['size']): reason='size'
        elif digest(p)!=r['registry_sha256']: reason='sha256'
        else: continue
        failures.append((r['filename'],reason))
    print(key,len(records)-len(failures),'/',len(records),'registered files matched')
    for fname,err in failures:print(err,fname)
    return not failures
if __name__=='__main__':
    if len(sys.argv)!=3: sys.exit('Usage: check_model.py SERVICE LOCAL_DIR')
    sys.exit(0 if check(sys.argv[1],Path(sys.argv[2])) else 1)
