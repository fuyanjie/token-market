"""Compare subject versus buyer-visible order categories on the original 168 requests."""
import csv,json,random,sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0,"..")
from evaluate import MODELS,PRICES,plan,write

def records(path):return [json.loads(s) for s in Path(path).read_text().splitlines()]
items=records("../items.jsonl")
types={r["id"]:r["evidence"] for r in records("../evidence_detail/annotations.jsonl") if r["domain"]=="history"}
def category(r):
    if r["domain"]=="history":return "history/"+types[r["id"]]
    if r["domain"]=="finance":
        if "finance_category" in r:
            return r["finance_category"]
        q=r["question"].splitlines()[-1].lower()
        if "average" in q or "midpoint" in q:return "finance/average"
        if any(s in q for s in ["percent","portion","ratio","rate of","margin"]):return "finance/ratio"
        return "finance/other"
    return r["domain"]
base={r["domain"]:[float(r[m]) for m in MODELS] for r in csv.DictReader(open("../historical_estimates.csv")) if r["rule"]=="subject"}
seen={(r["id"],r["model"]) for r in csv.DictReader(open("../visible_history.csv"))}
pred={m:{r["id"]:r["pred"] for r in records("../preds/"+m+".jsonl")} for m in MODELS}
scores={}
for r in items:
    key=category(r)
    if key in scores:continue
    prior=base[r["domain"]]
    scores[key]=list(prior)
    if key==r["domain"]:continue
    for j,m in enumerate(MODELS):
        hist=[x for x in items if category(x)==key and (x["split"]=="calibration" or (x["id"],m) in seen)]
        scores[key][j]=(8*prior[j]+sum(pred[m][x["id"]]==x["gold"] for x in hist))/(8+len(hist))
test=[r for r in items if r["split"]=="test"];random.Random(1240).shuffle(test)
out=[]; detail=[]
for price,fees,budget in [("equal",[1]*4,168),("tiered",PRICES,336)]:
    for rule,keys in [("subject",base),("fine",scores)]:
        labels=[x["domain"] if rule=="subject" else category(x) for x in test]
        choices=plan([dict(domain=k) for k in labels],keys,fees,budget)
        hits=0;pay=0
        for x,j in zip(test,choices):
            ok=int(pred[MODELS[j]][x["id"]]==x["gold"])
            hits+=ok;pay+=fees[j]
            detail.append(dict(price=price,rule=rule,id=x["id"],category=category(x),model=MODELS[j],correct=ok))
        out.append(dict(price=price,rule=rule,paid=pay,n=len(test),correct=hits))
write("replay.csv",out);write("orders.csv",detail)
