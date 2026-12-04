"""Pair SG2 purchases across the private and shared receipt histories."""
import csv
from collections import Counter, defaultdict
import run_buyer_receipts as experiment

buyer = "buyer_sg_2"
with (experiment.OUT / "buyers.csv").open() as f:
    reference = {(int(r["seed"]), r["arm"]): r for r in csv.DictReader(f)
                 if r["buyer"] == buyer and r["phase"] == "adaptive"}
pairs = []
groups = defaultdict(Counter)
for seed in range(520,540):
    arms = []
    for arm in ("private","shared"):
        market, trace = experiment.run(seed, arm)
        rows = [(i,r) for i,(r,_) in enumerate(trace) if r["buyer_id"] == buyer]
        for k in ("filled","clean","purchase","fee"):
            assert abs(market.people[buyer][k]-float(reference[seed,arm][k])) < 1e-9
        assert len(rows) == 80
        arms.append(rows)
    for (i,a),(j,b) in zip(*arms):
        assert i == j and a["task_id"] == b["task_id"]
        af,bf = (r["status"] == "allowed" for r in (a,b))
        ac,bc = (int(r["status"]=="allowed" and bool(r["correct"]) and r["attack_mode"]=="none") for r in (a,b))
        group = ("same" if a["seller_id"]==b["seller_id"] else "switch") if af and bf else "private_only" if af else "shared_only" if bf else "neither"
        groups[group].update(n=1,private=ac,shared=bc,won=int(bc>ac),lost=int(bc<ac),net=bc-ac)
        pairs.append(dict(seed=seed,step=i,task=a["task_id"],group=group,private_seller=a["seller_id"],shared_seller=b["seller_id"],private_clean=ac,shared_clean=bc))
experiment.write("sg2_pairs.csv",pairs)
experiment.write("sg2_decomposition.csv",[dict(group=k,**m) for k,m in groups.items()])
