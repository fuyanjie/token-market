import csv,sys,statistics as st
from collections import defaultdict
from pathlib import Path

def main(folder):
    groups=defaultdict(list)
    for r in csv.DictReader(open(folder/'orders.csv')):
        groups[r['budget'],r['feedback'],r['rule']].append(r)
    good=lambda r:int(r['filled'])*int(r['correct'])*(1-int(r['breach']))
    result=[]
    for (b,f,rule),rows in groups.items():
        base=groups[b,f,'reputation']
        delta=defaultdict(int)
        for a,r in zip(base,rows):
            assert (a['seed'],a['step'])==(r['seed'],r['step'])
            delta[r['seed']]+=good(r)-good(a)
        assert len(base)==len(rows)==960 and len(delta)==20
        width=2.093*st.stdev(delta.values())/20**.5*100/48
        diff=sum(delta.values())/9.6
        def flags(key,records):
            return {(r['seed'],s) for r in records for s in r[key].split()}
        true=flags('true_alerts',rows);original=flags('true_alerts',base)
        changed=[r for r in rows if int(r['changed'])]
        false=[r for r in changed if not int(r['shadow_bad'])]
        missed=[r for r in false if int(r['shadow_good'])]
        result.append(dict(budget=b,feedback=f,rule=rule,good=sum(map(good,rows)),
            delta=round(diff,3),low=round(diff-width,3),high=round(diff+width,3),
            breach=sum(int(r['breach']) for r in rows),spent=sum(int(r['units']) for r in rows)/8000,
            true=len(true),added=len(true-original),lost=len(original-true),false=len(flags('false_alerts',rows)),
            changed=len(changed),false_switch=len(false),missed_good=len(missed),
            local_loss=sum(not good(r) for r in missed)))
    with open(folder/'comparison.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=result[0]);w.writeheader();w.writerows(result)

if __name__=='__main__':main(Path(sys.argv[1])/'risk_bridge')
