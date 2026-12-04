"""Held-out four-service procurement with fixed posted fees and one purchase per request."""
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

MODELS = ["0.5","1.5","3","7"]
PRICES = [1,2,3,5]


def write(name,rows):
    with open(name,"w") as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)


def plan(items, scores, prices, budget):
    # dp[b] is the best forecast for filling all processed orders using exactly b credits.
    dp={0:0.}
    links=[]
    for r in items:
        nxt={}; link={}
        for spent,v in dp.items():
            for j,p in enumerate(prices):
                b=spent+p
                val=v+scores[r["domain"]][j]
                if b<=budget and val>nxt.get(b,-1)+1e-10:
                    nxt[b]=val;link[b]=(spent,j)
        links.append(link);dp=nxt
    b=max(dp,key=lambda n:(round(dp[n],9),-n)); chosen=[]
    for link in reversed(links):
        b,j=link[b];chosen.append(j)
    return list(reversed(chosen))


def main():
    items=[json.loads(l) for l in open("items.jsonl")]
    assert len(items)==len({r["id"] for r in items})==364
    pred={}
    for m in MODELS:
        rows=[json.loads(l) for l in open(f"preds/{m}.jsonl")]
        assert len(rows)==len(items) and {r["id"] for r in rows}=={r["id"] for r in items}
        pred[m]={r["id"]:r["pred"] for r in rows}
    for r in items:
        r["ok"]=[int(pred[m][r["id"]]==r["gold"]) for m in MODELS]
    test=[r for r in items if r["split"]=="test"]
    random.Random(1240).shuffle(test)
    dev=[r for r in items if r["split"]!="test"]
    history=[r for r in dev if r["split"]=="history"]
    ds=sorted({r["domain"] for r in items})
    def correct(rr,j):return sum(r["ok"][j] for r in rr)
    def tab(rr,**kw):
        return dict(**kw,n=len(rr),**{m:correct(rr,j) for j,m in enumerate(MODELS)},
                    disagree=sum(min(r["ok"])!=max(r["ok"]) for r in rr))
    write("subjects.csv",[tab([r for r in test if r["domain"]==d],domain=d) for d in ds])
    write("levels.csv",[tab([r for r in test if r["domain"]==d and r["level"]==l],domain=d,level=l)
                         for d,l in sorted({(r["domain"],r["level"]) for r in test})])
    cal=[r for r in dev if r["split"]=="calibration"]
    observed={m:[] for m in MODELS}
    assignments=[]
    for cell in sorted({r["level"] for r in history}):
        block=[r for r in history if r["level"]==cell]
        assert len(block)==8
        schedule=list(range(4))*2
        random.Random("history-"+cell).shuffle(schedule)
        for r,j in zip(block,schedule):
            observed[MODELS[j]].append(r)
            assignments.append(dict(id=r["id"],domain=r["domain"],model=MODELS[j],correct=r["ok"][j]))
    write("visible_history.csv",assignments)
    evidence=[cal+observed[m] for m in MODELS]
    overall=[(correct(evidence[j],j)+1)/(len(evidence[j])+2) for j in range(4)]
    rules={"overall":{d:overall for d in ds},"subject":{}}
    # Public calibration plus one visible purchase per historical question.
    for d in ds:
        groups=[[r for r in evidence[j] if r["domain"]==d] for j in range(4)]
        rules["subject"][d]=[(correct(g,j)+8*overall[j])/(len(g)+8) for j,g in enumerate(groups)]
    tally=[];orders=[];means={};prefs=[]
    for d in ds:
        for name,scores in rules.items():
            prefs.append(dict(domain=d,rule=name,**dict(zip(MODELS,scores[d]))))
    for regime,prices,budget in [("equal",[1]*4,len(test)),("tiered",PRICES,len(test)*2)]:
        for name,scores in rules.items():
            chosen=plan(test,scores,prices,budget)
            groups=defaultdict(list)
            for r,j in zip(test,chosen):
                groups[r["domain"] if name=="subject" else "all"].append(j)
                orders.append(dict(regime=regime,rule=name,id=r["id"],domain=r["domain"],model=MODELS[j],paid=prices[j],correct=r["ok"][j]))
            vals=[]
            for r in test:
                js=groups[r["domain"] if name=="subject" else "all"]
                vals.append(sum(r["ok"][j] for j in js)/len(js))
            means[regime,name]=vals
            tally.append(dict(regime=regime,rule=name,n=len(test),budget=budget,paid=sum(prices[j] for j in chosen),
                              correct=sum(r["ok"][j] for r,j in zip(test,chosen)),expected_correct=sum(vals),
                              **dict(zip(MODELS,[chosen.count(j) for j in range(4)]))))
    write("routing.csv",tally);write("orders.csv",orders);write("historical_estimates.csv",prefs)
    rng=random.Random(412)
    indices=[[i for i,r in enumerate(test) if r["domain"]==d] for d in ds]
    effects=[]
    for regime in ("equal","tiered"):
        delta=[a-b for a,b in zip(means[regime,"subject"],means[regime,"overall"])]
        draws=sorted(sum(delta[rng.choice(ix)] for ix in indices for _ in ix) for _ in range(2000))
        effects.append(dict(regime=regime,delta=sum(delta),low=draws[49],high=draws[1949]))
    write("effects.csv",effects)
    for r in tally:print(r)

if __name__=="__main__":main()
