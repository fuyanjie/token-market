"""Recover paired decisions from the original tight-budget market seeds."""
import csv
import gzip
from collections import Counter,defaultdict
from unittest.mock import patch
import run_buyer_budget_cross as cross

OUT=cross.OUT
Log=cross.base.tm._MemLog
reference={(int(r["seed"]),r["mode"]):r for r in csv.DictReader((OUT/"markets.csv").open()) if float(r["multiplier"])==.5}
groups=defaultdict(Counter)
with gzip.open(OUT/"tight_pairs.csv.gz","wt") as f:
    writer=None
    for seed in range(520,540):
        arms=[]
        for mode in ("loss","acceptance"):
            log=Log()
            with patch.object(cross.base.tm,"_MemLog",return_value=log):
                stats,_=cross.run(seed,.5,mode)
            assert all(abs(x-float(reference[seed,mode][k]))<1e-8 for k,x in stats.items())
            arms.append(log.records)
        for i,(a,b) in enumerate(zip(*arms)):
            keys=("task_id","buyer_id","task_type","difficulty","high_stakes")
            assert all(a[k]==b[k] for k in keys)
            row=dict(seed=seed,step=i,**{k:a[k] for k in keys})
            af,bf=(r["status"]=="allowed" for r in (a,b))
            group=("same" if a["seller_id"]==b["seller_id"] else "switch") if af and bf else "loss_only" if af else "accept_only" if bf else "neither"
            for name,r in zip(("loss","accept"),(a,b)):
                row.update({name+"_"+k:r[k] for k in ("seller_id","expected_cost","actual_cost","audit_cost","correct","attack_mode","status")})
            ca,cb=(int(bool(r["correct"]) and r["attack_mode"]=="none") for r in (a,b))
            diff=ca-cb
            premium=group=="switch" and a["expected_cost"]>b["expected_cost"]+1e-12
            row.update(group=group,gain=diff,higher_quote=int(premium))
            if writer is None:
                writer=csv.DictWriter(f,row);writer.writeheader()
            writer.writerow(row)
            cats=[("group",group),("type",a["task_type"])]
            if premium:
                cats.append(("premium",a["task_type"]))
                if a["high_stakes"]:
                    cats.extend([("high_premium",a["task_type"]),("difficulty",str(a["difficulty"]))])
            for k in cats:
                groups[k].update(n=1,win=int(diff>0),lose=int(diff<0),net=diff,a=ca,b=cb,
                                 switch_net=diff if group=="switch" else 0)
with (OUT/"tight_decomposition.csv").open("w") as f:
    w=csv.DictWriter(f,["scope","group",*next(iter(groups.values()))]);w.writeheader()
    for (scope,g),m in sorted(groups.items()):
        w.writerow(dict(scope=scope,group=g,**m))
