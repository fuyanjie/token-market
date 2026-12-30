"""Check archived means, five seed panels and optional CPU refit output by key."""
import csv,math,argparse
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)
def check(new=None):
    reference={}
    for suffix in ['means','seeds']:
        for r in read(HERE.parent/'data'/('buyer_order_'+suffix+'.csv')):
            metric=r['metric'] if r['panel']=='memory' else r['metric']+'_'+r['panel']
            for schedule in 'MCT':
                reference[schedule,r['arch'],r['buyer'],r.get('seed',''),metric]=float(r[schedule])
    def collect(paths):
        values={}
        for file in paths:
            for r in read(file):
                for k in list(r)[3:]:
                    if k=='seed':continue
                    key=(r['schedule'],r['arch'],r['buyer'],r.get('seed',''),k)
                    if key in values or not math.isfinite(float(r[k])):raise ValueError(key)
                    values[key]=float(r[k])
        return values
    cpu=collect([HERE/'cpu.csv'])
    accelerator=collect([HERE/'accelerator.csv',HERE/'accelerator_seeds.csv'])
    seen=set()
    for r in read(HERE/'comparison.csv'):
        key=tuple(r[k] for k in ('schedule','arch','buyer','seed','metric'))
        if key in seen:raise ValueError('duplicate key')
        seen.add(key)
        vals={'github':reference[key],'device':accelerator[key]}
        if not r['seed']:vals['cpu']=cpu[key]
        for field,x in vals.items():
            if not math.isclose(float(r[field]),x,abs_tol=1e-9,rel_tol=0):raise ValueError((key,field))
        for field in ['cpu','device']:
            if abs(float(r[field])-reference[key]-float(r[field+'_minus_github']))>1e-9:raise ValueError(key)
    if len(cpu)!=144 or len(seen)!=864 or set(accelerator)!=seen:raise ValueError('incomplete grid')
    print('18 settings, 144 means and 720 per-seed comparisons checked')
    if new:
        other=collect([new])
        if set(other)!=set(cpu):raise ValueError('Expected 18 complete rows')
        for metric in sorted({k[-1] for k in cpu}):
            print(metric,'max absolute difference from CPU',max(abs(other[k]-cpu[k]) for k in cpu if k[-1]==metric))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--means',type=Path)
    check(p.parse_args().means)
