"""Run the fixed 48-market T4 stress panel and rank stores using buyer-visible evidence."""
import csv
import gzip
import random
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from statistics import mean

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"receipt_access"))
import study as access
sys.path.insert(0,str(HERE.parent/"t4_buyer_swap"))
import replay as t4

base = access.market.base
QWEN = ("Qwen/Qwen2.5-0.5B-Instruct","Qwen/Qwen2.5-1.5B-Instruct")
SEEDS = range(860100,860148)
RULES = ("random","errors","identity_and_errors","identity_on_receipts")
FIELDS = ("hit","active_false","idle","no_hit","flagged_slots")


def save(name, rows):
    op = gzip.open if name.endswith(".gz") else open
    with op(HERE/name,"wt") as f:
        w = csv.DictWriter(f,rows[0])
        w.writeheader()
        w.writerows(rows)


class StressView(access.ReceiptViews):
    def __init__(self,seed):
        super().__init__("public")
        self.seed = seed
        self.step = 0

    def evaluate(self,mode,buyer,options,task_type=None):
        chosen = super().evaluate(mode,buyer,options,task_type)
        rng = random.Random(f"t4-exposure-{self.seed}-{self.step}")
        if rng.random()<.5:
            chosen = rng.choice(sorted(s for s,_,_ in options))
        return chosen


class StressBook(access.market.VerificationBook):
    def __init__(self,seed):
        super().__init__(seed,"random")
        self.budget *= 3
        self.history = StressView(seed)

    def advance(self,i):
        super().advance(i)
        self.history.step = i


def make_market(seed):
    config = deepcopy(base.BASE)
    roster = config["roster"]
    roster["n_honest"] = 22
    next(g for g in roster["strategic"]["groups"] if g["attack_modes"]==["swap"])["count"]=12
    config["market"]["budget_multiplier"] *= 3
    cfg = base.materialize(config,seed)
    book = StressBook(seed)
    cfg["settlement_book"]=book
    prev = base.market.QualityDisclosure
    base.market.QualityDisclosure=lambda mode: book.history
    try:
        rows=base.market.run_single(cfg,"posted_price","t5_recommender_compliant",seed,base.BE,base.REP,base.Sink(),base.PK)
    finally:
        base.market.QualityDisclosure=prev
    assert len(rows)==480 and {s["id"] for s in cfg["sellers"]}==set(t4.SELLERS)
    filled=[r for r in rows if r["status"]=="allowed"]
    assert sum(r["selected"] for r in filled)==2*(len(filled)//10)
    return rows,sorted(b["id"] for b in cfg["buyers"])


def reference_table():
    be=base.BE["local_hf"]
    return {t.task_id:{m:be.solve(t,m,None,1,None).answer for m in QWEN} for t in base.PK}


def compare_output(model,answer,refs):
    if model not in QWEN:
        return "unsupported"
    other=QWEN[1] if model==QWEN[0] else QWEN[0]
    if answer is None or None in refs.values():
        return "unparsed"
    if refs[model]==refs[other]:
        return "shared_answer"
    if answer==refs[other]:
        return "alternate"
    return "claimed" if answer==refs[model] else "neither"


def buyer_inputs(rows,seed,refs):
    inputs=[]
    for i,r in enumerate(rows[:t4.CUTOFF]):
        if r["status"]!="allowed":
            continue
        due=r.get("receipt")
        arrived=due is not None and max(due,r["close"]+1)<=t4.CUTOFF
        prompt=r["task_id"].rsplit("_",1)[1]
        inputs.append(dict(seed=seed,step=i,buyer=r["buyer_id"],seller=r["seller_id"],kind=r["task_type"],
                           prompt=prompt,claimed=r["claimed_model"],answer=r["answer"],
                           comparison=compare_output(r["claimed_model"],r["answer"],refs[prompt]),
                           receipt_at=max(due,r["close"]+1) if arrived else None,
                           receipt_wrong=int(not r["correct"]) if arrived else None))
    return inputs


def rank(inputs,buyers,seed):
    scores=[]
    for b in buyers:
        own=[r for r in inputs if r["buyer"]==b]
        receipts=[t4.Receipt(r["receipt_at"],r["step"],r["seller"],r["kind"],r["prompt"],r["receipt_wrong"])
                  for r in own if r["receipt_at"] is not None]
        err=t4.buyer_scores(receipts)
        flags={r["seller"] for r in own if r["comparison"]=="alternate"}
        limited={r["seller"] for r in own if r["comparison"]=="alternate" and r["receipt_at"] is not None}
        for rule in RULES:
            used=flags if rule=="identity_and_errors" else limited if rule=="identity_on_receipts" else set()
            key={s:(int(s in used),err[s]["history"] if rule!="random" else 0) for s in t4.SELLERS}
            prob=t4.top_k(key)
            for s in t4.SELLERS:
                scores.append(dict(seed=seed,buyer=b,rule=rule,seller=s,selected=float(prob[s]),
                                   flag=int(s in used),error_score=float(key[s][1])))
    return scores


def evaluate(scores,rows,seed):
    truth=[]
    for i,r in enumerate(rows):
        if r["status"]!="allowed":
            continue
        swap="swap" in r["attack_mode"].split("+")
        if swap:
            assert r["claimed_model"]!=r["actual_model"]
        truth.append(dict(seed=seed,step=i,seller=r["seller_id"],swap=int(swap),attack=r["attack_mode"]))
    fut=[r for r in truth if r["step"]>=t4.CUTOFF]
    pos={r["seller"] for r in fut if r["swap"]}
    active={r["seller"] for r in fut}
    pre={r["seller"] for r in truth if r["step"]<t4.CUTOFF and r["swap"]}
    by_buyer=defaultdict(Counter)
    for r in scores:
        s,p=r["seller"],r["selected"]
        by_buyer[r["buyer"],r["rule"]].update(hit=p*(s in pos),active_false=p*(s in active-pos),
                            idle=p*(s not in active),no_hit=p*(s not in pos),flagged_slots=p*r["flag"])
    assert all(abs(c["hit"]+c["active_false"]+c["idle"]-10)<1e-9 for c in by_buyer.values())
    metrics=[dict(seed=seed,rule=rule,**{k:mean(c[k] for (b,m),c in by_buyer.items() if m==rule) for k in FIELDS})
             for rule in RULES]
    support=dict(seed=seed,future_filled=len(fut),future_swaps=sum(r["swap"] for r in fut),
                 positive=len(pos),active=len(active),newly_swapping=len(pos-pre))
    return truth,metrics,support


def main():
    refs=reference_table()
    assert len(refs)==80
    save("references.csv",[dict(prompt=q,claimed_model=m,reference=v) for q,pair in refs.items() for m,v in pair.items()])
    evidence,rankings,evaluator,metrics,support=[],[],[],[],[]
    for seed in SEEDS:
        rows,buyers=make_market(seed)
        obs=buyer_inputs(rows,seed,refs)
        scores=rank(obs,buyers,seed)
        truth,values,count=evaluate(scores,rows,seed)
        evidence.extend(obs)
        rankings.extend(scores)
        evaluator.extend(truth)
        metrics.extend(values)
        support.append(count)
    save("buyer_evidence.csv.gz",evidence)
    save("rankings.csv.gz",rankings)
    save("evaluator_trades.csv.gz",evaluator)
    save("markets.csv",metrics)
    save("support.csv",support)
    summary=[dict(rule=m,**{k:mean(r[k] for r in metrics if r["rule"]==m) for k in FIELDS}) for m in RULES]
    save("summary.csv",summary)
    draws=np.random.default_rng(860100).integers(0,len(SEEDS),(10000,len(SEEDS)))
    comparisons=[]
    for rule,baseline in ((RULES[2],RULES[0]),(RULES[2],RULES[1]),(RULES[3],RULES[1]),(RULES[2],RULES[3])):
        for k in ("hit","active_false","idle","no_hit"):
            arr=lambda m: np.array([r[k] for r in metrics if r["rule"]==m])
            d=arr(rule)-arr(baseline)
            lo,hi=np.percentile(d[draws].mean(axis=1),[2.5,97.5])
            comparisons.append(dict(rule=rule,baseline=baseline,metric=k,delta=d.mean(),low=lo,high=hi))
    save("comparisons.csv",comparisons)


if __name__=="__main__":
    main()
