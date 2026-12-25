import random
from collections import Counter, defaultdict
from decimal import Decimal
from math import isclose

from hard_first import OUT, panel, read, write_csv
from replay import HERE, ROOT, build_synthetic_pool

def billed_orders(SOURCE, modes, scopes):
    cfg = panel.materialize(panel.load_config(str(ROOT/"configs/seller_contracts/market94.yaml")))
    shops = {s["id"]:s for s in cfg["sellers"]}
    buyers = {b["id"]:b for b in cfg["buyers"]}
    rep = panel.Reputation(cfg["models"])
    tasks = {t.task_id:t for t in build_synthetic_pool(cfg)}
    history = {(r["model"],r["task_type"]):r for r in read(HERE/"history/public_counts.csv")}
    refs = {(r["scope"],r["seed"],r["mode"]):r for r in read(SOURCE/"markets.csv")}
    batches = defaultdict(list)
    for r in read(SOURCE/"orders.csv.gz"):
        batches[r["scope"],r["seed"]].append(r)
    def prior(sid, task):
        model = shops[sid]["claimed_model"]
        h = history[model,task.task_type]
        return (int(h["correct"])+5*rep.accuracy(model,task.difficulty))/(5+int(h["verified"]))

    def backend(sid):
        return "real" if shops[sid]["backend"]=="local_hf" else "mock"

    for (scope,seed),rows in batches.items():
        if scope not in scopes: continue
        assert [int(x["step"]) for x in rows]==list(range(480))
        for mode in modes:
            receipts = panel.Market(int(seed),"risk",risk_receipts_by_type=True)
            receipts.priors = {}
            for i,r in enumerate(rows):
                receipts.deliver([])
                r[mode+"_verified"] = 0
                owner, sid = r["buyer"],r[mode+"_seller"]
                task = tasks[r["item"]]
                if r[mode+"_filled"]!="1":
                    continue
                receipts.priors[i] = prior(sid,task)
                cross = bool(int(r[mode+"_cross"]))
                if len(receipts.block)==9:
                    # Recover the selected order even when the paid verification never returns.
                    def priority(entry):
                        j,b,store,abroad = entry
                        q = receipts.quality(b,store,receipts.priors[j],rows[j]["kind"])[0]
                        return (.2 if abroad else 1.)*(1-q),random.Random(f"select-{seed}-{j}").random(),j
                    block = receipts.block + [(i,owner,sid,cross)]
                    order = max(block,key=priority)[0]
                    rows[order][mode+"_verified"] = 1
                receipts.record(dict(status="allowed",buyer_id=owner,seller_id=sid,task_type=task.task_type,
                    correct=int(r[mode+"_correct"]),attack_mode=r[mode+"_attack"],actual_cost=float(r[mode+"_paid"]),
                    audit_cost=0,cross_border=cross))
                assert all(rows[j][mode+"_verified"] for _,_,_,j in receipts.pending)
            ref = refs[scope,seed,mode]
            assert sum(r[mode+"_verified"] for r in rows)==int(ref["paid_verifications"])
            for field,metric in (("wrong_receipts","wrong"),("timely_correct","timely_right")):
                assert receipts.metrics[metric]==int(ref[field])

        yield scope, seed, rows, tasks, backend


def analyze(batch):
    SOURCE = OUT.parent/"logic_order"/batch
    groups=defaultdict(Counter)
    sellers=defaultdict(Counter)
    detail=[]
    for scope, seed, rows, tasks, backend in billed_orders(SOURCE, ("new","wide"), ("all",)):
        for r in rows:
            a,b=r["new_seller"],r["wide_seller"]
            kind=r["kind"]
            x={k:r[k] for k in ("seed","step","buyer","item","kind","difficulty")}
            x["question"]=tasks[r["item"]].question
            counts=dict(n=1)
            for mode,label in (("new","logic"),("wide","wide")):
                sid=r[mode+"_seller"]
                attack=r[mode+"_attack"]
                x[label+"_shop"]=sid
                x[label+"_attack"]=attack
                counts[label+"_good"]=int(r[mode+"_qualified"])
                counts[label+"_attacks"]=int(attack!="none")
                counts[label+"_total"]=Decimal(r[mode+"_paid"])+Decimal(str(panel.FEE))*r[mode+"_verified"]
                sellers[sid][label]+=counts[label+"_attacks"]
                sellers[sid][label+"_n"]+=1
            net=counts["wide_good"]-counts["logic_good"]
            counts.update(net=net,gain=int(net>0),loss=int(net<0),extra=counts["wide_total"]-counts["logic_total"],
                          attack_delta=counts["wide_attacks"]-counts["logic_attacks"])
            detail.append(dict(**x,**counts))
            route=a+"-"+b
            source=backend(a)+"-"+backend(b) if a!=b else "same"
            for dim,k in [("total","all"),("kind",kind),("level",kind+r["difficulty"]),("route",route),
                          ("source",source),("item",r["item"]),("kind_route",kind+route),("kind_source",kind+source)]:
                groups[dim,k].update(counts)
    assert len(detail)==9600
    for ref in read(SOURCE.parent/"comparison.csv"):
        if ref["batch"]==batch and ref["scope"]=="all" and ref["mode"]!="old":
            label="wide" if ref["mode"]=="wide" else "logic"
            g=groups["total","all"]
            assert isclose(float(g[label+"_total"]),float(ref["total"])) and g[label+"_good"]==int(ref["qualified"])
    write_csv(SOURCE/"logic_vs_wide.csv",detail)
    write_csv(SOURCE/"logic_vs_wide_groups.csv",[dict(dim=d,group=k,**g) for (d,k),g in sorted(groups.items())])
    print(batch,[(k,g["logic"],g["wide"]) for k,g in sellers.items() if g["logic"]+g["wide"]])
    for (d,k),g in sorted(groups.items()):
        if d in ("kind","source","total") or k=="arithmetic3" or d=="route" and abs(g["net"])>=6:
            print(k,g["logic_good"],g["wide_good"],g["net"],round(g["extra"],4),g["attack_delta"])
if __name__=="__main__":
    for batch in ("original","fresh"):
        analyze(batch)
