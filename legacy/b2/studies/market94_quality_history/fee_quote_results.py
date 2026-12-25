"""Pair the quote experiment and follow the original 122 failed transfers into s42."""
import csv
import gzip
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).parent/"results"
OUT=ROOT/"fee_quote"


def read(path):
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rt",newline="",encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(name,rows):
    with (OUT/name).open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def main():
    cohort={}
    for r in read(ROOT/"risk_order_analysis/orders.csv"):
        if (r["scope"],r["stage"],r["new_seller"],r["old_qualified"],r["new_qualified"]) == ("qwen","switch","s42","1","0"):
            cohort[r["seed"],r["step"]]=r
    assert len(cohort)==122
    totals=defaultdict(Counter)
    records=read(OUT/"markets.csv")
    assert len(records)==80
    for r in records:
        g=totals[r["scope"],r["mode"]]
        for k in ("requests","filled","correct","qualified","paid_verifications","s42","fee_shop_orders","new_destination_orders"):
            g[k]+=int(r[k])
        for k in ("purchase","verification_fee"):
            g[k]+=Decimal(r[k])
    for g in totals.values():
        assert g["requests"]==9600
        g["total"]=g["purchase"]+g["verification_fee"]
    pairs=[]; rescued=[];mechanism=defaultdict(Counter)
    for seed in range(520,540):
        records=read(OUT/f"{seed}.csv.gz")
        for scope in ("all","qwen"):
            rows=[[r for r in records if r["scope"]==scope and r["mode"]==m] for m in ("checkout","itemized")]
            assert len(rows[0])==len(rows[1])==480
            for a,b in zip(*rows):
                assert all(a[k]==b[k] for k in ("seed","step","buyer","task"))
                key=(a["seed"],a["step"])
                q0,q1=int(a["qualified"]),int(b["qualified"])
                group="other"
                if scope=="qwen" and key in cohort:
                    original=cohort[key]
                    assert original["task"]==b["task"] and original["buyer"]==b["buyer"] and a["seller"]=="s42" and q0==0
                    group="122"
                    outcome=("rescued" if q1 else "unfilled" if b["filled"]=="0" else
                             "wrong" if b["correct"]=="0" else "correct_unqualified")
                    rescued.append(dict(seed=seed,step=a["step"],buyer=b["buyer"],task=b["task"],kind=original["kind"],
                        previous_store=original["old_seller"],checkout_store=a["seller"],itemized_store=b["seller"],
                        checkout_correct=a["correct"],itemized_correct=b["correct"],itemized_qualified=q1,itemized_attack=b["attack"],outcome=outcome,
                        checkout_paid=a["paid"],itemized_paid=b["paid"]))
                delta=q1-q0
                stage="fill" if a["filled"]!=b["filled"] else "switch" if a["seller"]!=b["seller"] and a["filled"]=="1" else "same"
                m=mechanism[scope,stage]
                m.update(orders=1,won=int(delta>0),lost=int(delta<0),net=delta,
                         delta_purchase=Decimal(b["paid"])-Decimal(a["paid"]))
                pairs.append(dict(scope=scope,seed=seed,step=b["step"],buyer=b["buyer"],task=b["task"],group=group,stage=stage,
                    checkout_seller=a["seller"],itemized_seller=b["seller"],checkout_qualified=q0,itemized_qualified=q1,delta=delta))
    for scope in ("all","qwen"):
        old,new=totals[scope,"checkout"],totals[scope,"itemized"]
        assert sum(r["delta"] for r in pairs if r["scope"]==scope)==new["qualified"]-old["qualified"]
    assert len(rescued)==122
    write("comparison.csv",[dict(scope=s,mode=m,**g) for (s,m),g in totals.items()])
    write("paired_changes.csv",pairs);write("s42_122.csv",rescued)
    write("decomposition.csv",[dict(scope=s,stage=t,**v) for (s,t),v in mechanism.items()])
    print("cohort",Counter(r["outcome"] for r in rescued))
    for k in ("kind","itemized_store"):
        print(k,[(label,len(items),sum(r["itemized_qualified"] for r in items)) for label in sorted({r[k] for r in rescued}) if (items:=[r for r in rescued if r[k]==label])])


if __name__=="__main__":
    main()
