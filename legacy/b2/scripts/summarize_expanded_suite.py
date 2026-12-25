"""Aggregate paired host shards and compare independent controls to their archived rows."""
import argparse
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

def read(path):
    op=gzip.open if path.suffix==".gz" else open
    with op(path,"rt",newline="") as f:
        yield from csv.DictReader(f)

def write(path,rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def add(total,record,fields):
    for key in fields:
        v=record[key]
        if v!="":
            total[key]+=float(v) if any(c in v for c in ".eE") else int(v)

def table(out,name,groups,keys):
    write(out/name,[{**dict(zip(keys,k)),**v} for k,v in sorted(groups.items())])

def main(out,subjects):
    countries=defaultdict(Counter); buyers=defaultdict(Counter)
    mix=defaultdict(Counter); details=defaultdict(Counter); flows=defaultdict(Counter)
    geography=defaultdict(Counter); by_seed=defaultdict(Counter)
    verified=[]
    base=out.parent
    market82=[]
    extended=defaultdict(Counter)
    for host in ("h117","h143"):
        run=json.loads((out/host/"out/run.json").read_text())
        manifest=json.loads((out/host/"mixed/run.json").read_text())
        assert not run["failures"] and manifest["seeds"]==run["seeds"]
        for seed in run["seeds"]:
            block=out/host/"out"/f"countries_{seed}"
            for r in read(block/"summary.csv"):
                add(countries[r["arm"],],r,[k for k in r if k!="arm"])
            for size in (82,94):
                rows=list(read(out/host/"out"/f"buyers{size}_{seed}.csv"))
                assert len(rows)==7
                for r in rows:
                    assert r["seed"]==str(seed) and int(r["requests"])==480
                    add(buyers[size,r["budget_multiplier"],r["rule"]],r,["requests","filled","correct","qualified","purchase"])
                    if r["paid_verifications"]:
                        add(buyers[size,r["budget_multiplier"],r["rule"]],r,["paid_verifications","verification_fee","timely_correct"])
                if size==82:
                    market82+=rows
            extra_rows=list(read(out/host/"extended"/f"{seed}.csv"))
            assert len(extra_rows)==15 and all(r["requests"]=="480" for r in extra_rows)
            for r in extra_rows:
                add(extended[r["budget_multiplier"],r["rule"]],r,["requests","filled","correct","qualified","purchase",
                    "new_destination_orders","paid_verifications","verification_fee","timely_correct","wrong_receipts"])
            reference=None
            files=list((out/host/"mixed").glob(f"{seed}_*.csv.gz"))
            assert len(files)==12
            for f in sorted(files):
                rows=list(read(f))
                assert len(rows)==280
                selected=[tuple(r[k] for k in ("step","buyer","kind","item","requested","sensitivity","consent")) for r in rows]
                if reference is None:
                    reference=selected
                assert reference==selected
                for r in rows:
                    k=(r["rule"],int(r["protect"]),int(r["down_cap"]))
                    for target in (mix[k],details[(*k,r["kind"],r["domain"])],flows[(*k,r["status"])],geography[(*k,r["origin"],r["country"])],by_seed[(*k,seed)]):
                        add(target,r,["filled","correct","qualified","down","breach","extra","paid"])
                        target["requests"]+=1
    assert all(t["requests"]==5600 for t in mix.values()) and len(mix)==12
    # Keep missing verification metrics separate from measured zeros.
    for counts in buyers.values():
        for k in ("paid_verifications","verification_fee","timely_correct"):
            counts.setdefault(k,"")
    for counts in extended.values():
        for k in ("paid_verifications","verification_fee","timely_correct","wrong_receipts"):
            counts.setdefault(k,"")
    table(out,"buyers94_extended.csv",extended,["budget_multiplier","rule"])
    table(out,"countries.csv",countries,["arm"])
    table(out,"buyers.csv",buyers,["shops","budget_multiplier","rule"])
    keys=["rule","protect","down_cap"]
    table(out,"mixed.csv",mix,keys)
    table(out,"mixed_by_subject.csv",details,keys+["kind","domain"])
    table(out,"mixed_by_status.csv",flows,keys+["status"])
    table(out,"mixed_by_corridor.csv",geography,keys+["buyer_country","shop_country"])
    table(out,"mixed_by_seed.csv",by_seed,keys+["seed"])
    assert market82==list(read(base/"market82_buyer_strategies/markets.csv"))
    verified.append("82-shop buyer strategies: 140 seed/arm rows")
    for r in read(base/"country_market94/summary.csv"):
        for key,v in countries[r["arm"],].items():
            assert math.isclose(v,float(r[key]),rel_tol=1e-10,abs_tol=1e-9),(r["arm"],key)
    verified.append("Seven-country benchmark: six aggregate rows")
    for name in ("seller_contracts82","tier_contracts"):
        current=out/"h117/out"/("tiers" if name=="tier_contracts" else name)
        for f in sorted(current.glob("*.csv*")):
            assert list(read(f))==list(read(base/name/f.name)),f
            verified.append(f"{name}/{f.name}")
    for f in sorted((out/"h143/out/subjects").rglob("*.csv")):
        rel=f.relative_to(out/"h143/out/subjects")
        assert list(read(f))==list(read(subjects/rel)),rel
        verified.append("subjects/"+str(rel))
    for panel in ("buyer_receipts","buyer_purpose","buyer_budget_cross"):
        f=out/"controls"/panel/"summary.csv"
        assert list(read(f))==list(read(base/panel/f.name)),f
        verified.append(panel+"/summary.csv")
    (out/"verification.txt").write_text("\n".join(verified)+"\n")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("subjects",type=Path)
    a=p.parse_args();main(a.out,a.subjects)
