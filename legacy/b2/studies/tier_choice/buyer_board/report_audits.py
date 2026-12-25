from pathlib import Path
import sys,csv,statistics
from collections import defaultdict,Counter

def main(d):
    groups=defaultdict(list)
    for r in csv.DictReader(open(d/'orders.csv')):
        groups[r['budget'],r['feedback'],r['rule']].append(r)
    def index(rows):
        slots={};first={};good=Counter();breach=0
        for r in rows:
            seed=r['seed']
            good[seed]+=int(r['filled'])*int(r['correct'])*(1-int(r['breach']))
            breach+=int(r['breach'])
            if r['slot']=='' :continue
            assert int(r['step'])<=int(r['slot'])
            slots[seed,r['slot']]=r
            if r['breach']=='1' and r['due'] and int(r['due'])<48:
                key=seed,r['shop']
                first[key]=min(first.get(key,48),int(r['due']))
        return slots,first,good,breach
    scores=[];shops=[];slots=[]
    for (b,f,rule),rows in groups.items():
        if rule!='priority':continue
        for ref in ('confirmed','backfill'):
            if (b,f,ref) not in groups:continue
            ctx=dict(budget=b,feedback=f,ref=ref)
            a,x,g,h=index(groups[b,f,ref])
            z,y,k,l=index(rows)
            assert len(z)==380 and (ref!='backfill' or a.keys()==z.keys())
            ca,cz=[Counter((seed,r['shop']) for (seed,j),r in group.items()) for group in (a,z)]
            for seed,s in ca.keys()|cz.keys():
                key=seed,s
                shops.append(dict(**ctx,seed=seed,shop=s,before=ca[key],after=cz[key],
                                  first_before=x.get(key,''),first_after=y.get(key,'')))
            for key,r in z.items():
                orig=a.get(key,{})
                slots.append(dict(**ctx,seed=key[0],slot=key[1],old_order=orig.get('step',''),old_shop=orig.get('shop',''),
                    new_order=r['step'],new_shop=r['shop'],signal=r['audit_score']))
            common=x.keys()&y.keys()
            diffs=[(k[s]-g[s])*100/48 for s in k]
            mu=statistics.mean(diffs);width=2.093*statistics.stdev(diffs)/20**.5
            scores.append(dict(**ctx,checks=len(a),good0=sum(g.values()),good1=sum(k.values()),delta=round(mu,3),
                low=round(mu-width,3),high=round(mu+width,3),breach0=h,breach1=l,found0=len(x),found1=len(y),
                earlier=sum(y[i]<x[i] for i in common),later=sum(y[i]>x[i] for i in common),
                added=len(y.keys()-x.keys()),lost=len(x.keys()-y.keys()),
                displaced=sum(a[i]['shop']!=z[i]['shop'] for i in a),reduced=len(ca-cz),zero=len(ca.keys()-cz.keys()),
                positive=sum(float(r['audit_score'])>0 for r in z.values()),
                positive_breach=sum(float(r['audit_score'])>0 and int(r['breach']) for r in z.values())))
    for name,rows in [('comparison',scores),('shops',shops),('slots',slots)]:
        with open(d/(name+'.csv'),'w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)

if __name__=='__main__':main(Path(sys.argv[1])/('split_bridge' if '--split' in sys.argv else 'audit_bridge'))
