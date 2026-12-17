"""Check the release tables and reconstruct three headline comparisons, no dependencies."""
from pathlib import Path
from collections import Counter
import csv, hashlib, math

ROOT = Path(__file__).resolve().parent

def require(condition, message):
    if not condition:
        raise ValueError(message)

def rows(name):
    with (ROOT / 'data' / name).open(encoding='utf8', newline='') as f:
        yield from csv.DictReader(f)

def main():
    for line in (ROOT / 'SHA256SUMS').read_text().splitlines():
        sha, name = line.split('  ',1)
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest()==sha, name)
    swap = [r for r in rows('f1/f1_surface.csv') if r['source']=='basket' and r['mode']=='swap' and float(r['cost'])==60]
    require(len(swap)==9,'Figure 1 grid')
    for r in swap:
        p = int(r['pts']) / int(r['n'])
        require(math.isclose(p, float(r['attempt']), abs_tol=1e-10), 'swap rate')
        if float(r['audit']) in (0,.1):
            require((float(r['audit']),int(r['pts']),int(r['n'])) in [(0,1968,2120),(.1,431,2120)],'Figure 1')
            print(f"F1 audit {float(r['audit']):.0%}: {r['pts']}/{r['n']} = {p:.1%}")
    curves = [r for r in rows('f2/differences.csv') if r['family']=='adaptive' and r['kind']=='all' and r['contrast']=='11-00']
    require(len({r['risk'] for r in curves})==len(curves)==11, 'Figure 2 grid')
    for r in curves:
        value = float(r['raw_wallet'])*100/40
        require(math.isclose(value,float(r['value']),abs_tol=1e-8),'per-100 score')
        lo,hi = float(r['cross_primary_lo']),float(r['cross_primary_hi'])
        require(lo <= 0 <= hi,'J11-J00 band')
        if float(r['risk'])==.1:
            print(f'F2 10% J11-J00: {value:+.3f} [{lo:+.3f}, {hi:+.3f}] per 100')
    scores={(r['market'],r['method']):float(r['UG']) for r in rows('f3/f3_ranking.csv')}
    require(len(scores)==360,'six markets x sixty policies')
    counts=Counter()
    for r in rows('f3/f3_interactions.csv'):
        if (r['first'],r['second'])!=('D','E'):
            continue
        d,e=[scores[m,r['m1']]-scores[m,r['m2']] for m in 'DE']
        require(abs(d-float(r['d1']))<1e-7 and abs(e-float(r['d2']))<1e-7,'score contrast')
        counts['total']+=1
        if min(abs(d),abs(e))<=1e-8:
            continue
        counts['comparable']+=1
        counts['changed']+=int(d*e<0)
        for key in ('market','cross'):
            l1,h1,l2,h2=[float(r[key+'_'+col]) for col in ('d1lo','d1hi','d2lo','d2hi')]
            counts[key+'_both']+=int(h1<0<l2 or h2<0<l1)
    ref,=[r for r in rows('f3/f3_changes.csv') if r['first']=='D' and r['second']=='E']
    require(counts['total']==1770,'pair coverage')
    for key in ['comparable','changed','market_both','cross_both']:
        require(counts[key]==int(ref[key]),key)
    print('F3 D -> E:',dict(counts))

if __name__=='__main__':
    main()
