"""Buyer-local receipt rankings for future model substitution in the archived v9 panel."""
import csv
import gzip
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from statistics import mean

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "receipt_access/orders.csv.gz"
CUTOFF = 320
SLOTS = 10
SELLERS = tuple(f"s{i:02d}" for i in range(40))
RULES = ("random", "last", "history")


@dataclass(frozen=True)
class Receipt:
    arrival: int
    step: int
    seller: str
    kind: str
    prompt: str
    wrong: int


def visible_before_cut(rows):
    visible = defaultdict(list)
    for r in rows[:CUTOFF]:
        if not r["receipt"]:
            continue
        arrival = max(int(r["receipt"]), int(r["close"])+1)
        if arrival <= CUTOFF:
            # A returned receipt reports its order's correctness, including late receipts.
            visible[r["buyer"]].append(Receipt(arrival, int(r["step"]), r["seller"],
                         r["kind"], r["task"].rsplit("_",1)[1], int(r["wrong_found"])))
    return visible


def buyer_scores(receipts):
    latest_prompt = {}
    for r in sorted(receipts,key=lambda e:(e.arrival,e.step)):
        latest_prompt[r.seller,r.prompt] = r
    by_seller = defaultdict(list)
    by_kind = defaultdict(Counter)
    for r in latest_prompt.values():
        by_seller[r.seller].append(r)
        by_kind[r.kind].update(n=1,wrong=r.wrong)
    result = {}
    for s in SELLERS:
        evidence = by_seller[s]
        n = len(evidence)
        last = Fraction(1,2)
        history = Fraction(0)
        if n:
            last_at = max(r.arrival for r in evidence)
            recent = [r.wrong for r in evidence if r.arrival==last_at]
            last = Fraction(sum(recent),len(recent))
            for kind in {r.kind for r in evidence}:
                obs = [r.wrong for r in evidence if r.kind==kind]
                total = by_kind[kind]
                # Smoothed reference error on this buyer's other sellers' receipts of this type.
                ref = Fraction(1+total["wrong"]-sum(obs),2+total["n"]-len(obs))
                history += sum(obs)-len(obs)*ref
            history /= n+5
        result[s] = dict(random=0,last=last,history=history,n=n)
    return result


def top_k(scores):
    cut = sorted(scores.values(),reverse=True)[SLOTS-1]
    above = sum(v>cut for v in scores.values())
    tie_share = Fraction(SLOTS-above,sum(v==cut for v in scores.values()))
    p = {s: 1 if v>cut else tie_share if v==cut else 0 for s,v in scores.items()}
    assert sum(p.values())==SLOTS
    return p


def save(file,items):
    opener = gzip.open if file.endswith(".gz") else open
    with opener(HERE/file,"wt") as f:
        w = csv.DictWriter(f,items[0])
        w.writeheader()
        w.writerows(items)


def main():
    markets = defaultdict(list)
    with gzip.open(SOURCE,"rt") as f:
        for r in csv.DictReader(f):
            if r["policy"]=="public":
                markets[int(r["seed"])].append(r)
    details, metrics, coverage, positive_history = [], [], [], []
    for seed,rows in sorted(markets.items()):
        assert [int(r["step"]) for r in rows]==list(range(480))
        visible = visible_before_cut(rows)
        buyers = sorted({r["buyer"] for r in rows[:CUTOFF]})
        assert len(buyers)==6
        future = [r for r in rows[CUTOFF:] if r["filled"]=="1"]
        active = {r["seller"] for r in future}
        swaps = [r for r in future if "swap" in r["attack"].split("+")]
        positive = {r["seller"] for r in swaps}
        for seller in sorted(positive):
            receipts = [r for events in visible.values() for r in events if r.seller==seller]
            positive_history.append(dict(seed=seed,seller=seller,future_swap_orders=sum(r["seller"]==seller for r in swaps),
                            earlier_visible=len(receipts),earlier_wrong=sum(r.wrong for r in receipts),
                            buyers_with_evidence=sum(any(r.seller==seller for r in events) for events in visible.values())))
        coverage.append(dict(seed=seed, prior_swap_orders=sum("swap" in r["attack"].split("+")
                             for r in rows[:CUTOFF] if r["filled"]=="1"),
                       future_filled=len(future), future_swap_orders=len(swaps),
                       future_positive_sellers=len(positive),future_active_sellers=len(active),
                       visible_receipts=sum(map(len,visible.values()))))
        for buyer in buyers:
            scores = buyer_scores(visible[buyer])
            for rule in RULES:
                p = top_k({s:d[rule] for s,d in scores.items()})
                # Preserve each rule's slot allocation between rated and unrated shops,
                # then randomize within each group to isolate the value of ordering.
                group_p = {k:mean([Fraction(p[s]) for s in SELLERS if bool(scores[s]["n"])==k])
                           for k in {bool(d["n"]) for d in scores.values()}}
                out = Counter()
                for s in SELLERS:
                    n=scores[s]["n"]
                    prob=float(p[s])
                    out.update(hit=prob*(s in positive),active_negative=prob*(s in active-positive),
                               idle=prob*(s not in active),no_evidence=prob*(n==0),only_one=prob*(n==1),
                               matched_random_hit=float(group_p[bool(n)])*(s in positive))
                    details.append(dict(seed=seed,buyer=buyer,rule=rule,seller=s,prior_questions=n,
                              score=float(scores[s][rule]),selection_probability=prob,
                              future_traded=int(s in active),future_swapped=int(s in positive)))
                assert abs(out["hit"]+out["active_negative"]+out["idle"]-SLOTS)<1e-9
                metrics.append(dict(seed=seed,buyer=buyer,rule=rule,**out))
    save("seller_scores.csv.gz",details)
    save("buyer_results.csv",metrics)
    save("market_support.csv",coverage)
    save("positive_history.csv",positive_history)
    seeds=sorted(markets)
    assert seeds==list(range(720,740))
    per_market = []
    for seed in seeds:
        for rule in RULES:
            group = [r for r in metrics if r["seed"]==seed and r["rule"]==rule]
            per_market.append(dict(seed=seed,rule=rule,**{k:mean(r[k] for r in group)
                       for k in ("hit","active_negative","idle","no_evidence","only_one","matched_random_hit")}))
    save("markets.csv",per_market)
    summary=[]
    for rule in RULES:
        group=[r for r in per_market if r["rule"]==rule]
        summary.append(dict(rule=rule,**{k:mean(r[k] for r in group) for k in group[0] if k not in ("seed","rule")}))
    save("summary.csv",summary)
    draws=np.random.default_rng(720739).integers(0,len(seeds),(10000,len(seeds)))
    contrasts=[]
    for rule,cmp in (("last","random"),("history","random"),("history","last"),
                     ("history","matched_random_hit"),("last","matched_random_hit")):
        def data(method,metric):
            return np.array([r[metric] for r in per_market if r["rule"]==method])
        ref = data(rule,cmp) if cmp=="matched_random_hit" else data(cmp,"hit")
        d=data(rule,"hit")-ref
        lo,hi=np.percentile(d[draws].mean(axis=1),[2.5,97.5])
        contrasts.append(dict(rule=rule,compared_to=cmp,delta=d.mean(),low=lo,high=hi))
    save("contrasts.csv",contrasts)


if __name__=="__main__":
    main()
