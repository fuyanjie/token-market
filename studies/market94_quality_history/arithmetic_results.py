"""Check private audit evidence and attribute spending to verified orders."""
from collections import Counter, defaultdict
from math import isclose
from concurrent.futures import ProcessPoolExecutor
from logic_vs_wide import billed_orders
from hard_first_results import analyze, ROOT, OUT, HERE, panel, read, write_csv

DEST = OUT.parent/"arithmetic_order"
MODES = ("old","new","wide")


def summarize(batch):
    cfg = panel.materialize(panel.load_config(str(ROOT/"configs/seller_contracts/market94.yaml")))
    history = {(r["model"],r["task_type"]):r for r in read(HERE/"history/public_counts.csv")}
    totals = analyze(batch,cfg,history,DEST)
    folder=DEST/batch
    decisions={(r["scope"],r["seed"],r["step"]):r for r in read(folder/"decisions.csv")}
    groups=defaultdict(Counter)
    changes=[]
    for scope,seed,rows,tasks,_ in billed_orders(folder, MODES, ("all","qwen")):
        for r in rows:
            kind=r["kind"]
            d=decisions.get((scope,seed,r["step"]))
            if d and d["chosen"]!=d["discounted_winner"]:
                assert kind in ("arithmetic","logic") and r["difficulty"]=="3"
            for mode in MODES:
                hit=r[mode+"_attack"] not in ("none","")
                sid=r[mode+"_seller"]
                cost=float(r[mode+"_paid"])+panel.FEE*r[mode+"_verified"]
                r[mode+"_total"]=cost
                counts=dict(filled=int(r[mode+"_filled"]),cost=cost,good=int(r[mode+"_qualified"]),
                            attacks=int(hit),s28=int(hit and sid=="s28"),s07=int(hit and sid=="s07"))
                for group in ("all",kind,kind+r["difficulty"]):
                    groups[scope,mode,group].update(counts)
            if r["old_qualified"]!=r["new_qualified"] or r["old_attack"]!=r["new_attack"]:
                changes.append(dict(**r,question=tasks[r["item"]].question))
    for ref in totals:
        g=groups[ref["scope"],ref["mode"],"all"]
        assert g["good"]==ref["qualified"] and isclose(g["cost"],float(ref["total"]))
    write_csv(folder/"changes.csv",changes)
    path=folder/"capacity_pairs.csv"
    if path.exists():
        pairs=read(path)
        for r in pairs:
            for tag in ("gain","loss"):
                r[tag+"_kind"]=tasks[r[tag+"_item"]].task_type
        write_csv(path,pairs)
    return [dict(batch=batch,scope=s,mode=m,group=k,**g) for (s,m,k),g in groups.items()]


if __name__=="__main__":
    with ProcessPoolExecutor(3) as workers:
        batches=list(workers.map(summarize,("63000","64000","65000")))
    write_csv(DEST/"comparison.csv",[r for rows in batches for r in rows])
