"""Clock and fixed-routing controls for the completed test panel."""
from types import SimpleNamespace
from run import *

def check_clock():
    buyer=SimpleNamespace(spent=0)
    bk=Book(1,"C",1,0,1,0,20)
    for i,delay,correct,reveal in [(0,0,True,True),(1,4,False,True),(2,8,True,False),(3,8,True,True)]:
        bk.advance(i)
        bk.trade(i,buyer,dict(add=1,fee=0,path="local",v=1,delay=delay),correct,reveal,0,{})
    assert (bk.held,bk.paid)==(3,1)
    bk.advance(5); assert (bk.held,bk.paid)==(2,1)
    bk.advance(10); assert (bk.held,bk.paid)==(1,1)
    bk.finish(4);assert (bk.held,bk.paid,buyer.spent)==(0,2,2)

def diagnose(seed):
    ref,_=run(seed,"ref")
    rows=[]
    for l in (0,4):
        for credit in (False,True):
            data,book=run(seed,"C",.2,l,1,.05,route=ref,credit=credit)
            rows.append(dict(seed=seed,delay=l,credit=credit,**metrics(data,book)))
    return rows
if __name__=="__main__":
    check_clock()
    LOCK.update(json.loads((OUT/"calibration.json").read_text()))
    with mp.get_context("fork").Pool(6) as p: rows=sum(p.map(diagnose,TEST),[])
    with (OUT/"fixed_route.csv").open("w") as f:
        out=csv.DictWriter(f,fieldnames=rows[0]);out.writeheader();out.writerows(rows)
