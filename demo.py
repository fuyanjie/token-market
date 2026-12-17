"""Synthetic pricing demonstration. No task or benchmark data."""
from collections import Counter
from market82 import technology
from market82.catalog import MODEL, TIERS, LEVEL
from math import isclose

def synthetic_book():
    shops=[]
    for i in range(70):
        j=i%4
        shops.append(dict(slot=f'toy{i:02d}',zone=('CN','SG','BR')[i%3],level=j,
                          inp=(j+1)*0.1,out=(j+1)*0.4,group='honest'))
    return {'shops':shops}

def demo():
    from unittest.mock import patch
    counts=Counter()
    technology.layout.cache_clear()
    technology.placement.cache_clear()
    try:
        with patch.object(technology,'book',synthetic_book):
            for turn in range(12):
                for _,shop,meta,_,m,a,b in technology.layout(0,turn,'mixed','P1',8):
                    if not isclose(a*8+b,8*meta['inp']+meta['out']):
                        raise ValueError('price anchor')
                    counts[shop,m]+=1
    finally:
        technology.layout.cache_clear()
        technology.placement.cache_clear()
    if (sum(counts.values())!=840 or {m for _,m in counts}!=set(MODEL)
        or any(n*len(TIERS[LEVEL[m]])!=12 for (_,m),n in counts.items())):
        raise ValueError('rotation')
    print('Synthetic demo: 10 models, 70 simulated stores, 840 placements. No inference or task scores.')

if __name__=='__main__':
    demo()
