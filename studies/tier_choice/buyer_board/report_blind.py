"""Aggregate paired market scores without publishing items or market identifiers."""
import csv
import statistics as st
import sys
from pathlib import Path
from collections import defaultdict

def report(folder):
    rows=[]
    for panel in ('joint','questions','market'):
        groups=defaultdict(dict)
        with (folder/panel/'markets.csv').open() as f:
            for r in csv.DictReader(f):
                assert int(r['requests'])==48
                assert float(r['spent'])<=dict(tight=31.5,wide=60)[r['budget']]
                groups[r['budget'],r['feedback']].setdefault(r['seed'],{})[r['rule']]=r
        assert len(groups)==4
        for (budget,feedback),markets in groups.items():
            assert len(markets)==20 and all(len(m)==5 for m in markets.values())
            row=dict(panel=panel,budget=budget,feedback=feedback)
            for metric in ('per100','breach','spent'):
                a,b=[[float(m[rule][metric]) for m in markets.values()] for rule in ('quality','reputation')]
                diff=[y-x for x,y in zip(a,b)]
                width=2.093*st.stdev(diff)/20**.5
                for key,val in zip(('before','after','delta','low','high'),
                                   (st.mean(a),st.mean(b),st.mean(diff),st.mean(diff)-width,st.mean(diff)+width)):
                    row[metric+'_'+key]=round(val,6)
            rows.append(row)
    with (folder/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


def attribution(folder):
    from collections import Counter
    pairs=defaultdict(dict)
    with (folder/'joint/orders.csv').open() as f:
        for r in csv.DictReader(f):
            if r['rule'] in ('quality','reputation'):
                key=tuple(r[k] for k in ('budget','feedback','seed','step','buyer','item'))
                assert r['rule'] not in pairs[key]
                pairs[key][r['rule']]=r
    counts=Counter()
    assert len(pairs)==3840
    for key,pair in pairs.items():
        a,b=pair['quality'],pair['reputation']
        change='+'.join(k for k in ('shop','model','cap') if a[k]!=b[k]) or 'same'
        if a['filled']!=b['filled']:change='filled'
        states=tuple(int(r[k]) for r in (a,b) for k in ('filled','breach','correct'))
        counts[(*key[:2],change,*states)]+=1
    with (folder/'attribution.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['budget','feedback','change','before_filled','before_breach','before_correct',
                    'after_filled','after_breach','after_correct','requests','net_good'])
        for key,n in sorted(counts.items()):
            x,y,z,u,v,t=key[-6:]
            w.writerow([*key,n,n*(u*(1-v)*t-x*(1-y)*z)])

if __name__=='__main__':
    report(Path(sys.argv[1]))
    attribution(Path(sys.argv[1]))
