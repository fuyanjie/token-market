"""Paired procurement with scarce buyer-funded or collectively funded receipts."""
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_buyer_purpose as base

FEE = 0.000765
ARMS = ("none", "random", "risk", "value", "private", "shared", "fund")
OUT = ROOT / "results/buyer_receipts"


class Market:
    def __init__(self, seed, arm):
        self.seed, self.arm = seed, arm
        self.step = -1
        self.pending, self.block = [], []
        self.context, self.truth = {}, {}
        self.history = defaultdict(Counter)
        self.metrics, self.paid = Counter(), Counter()
        self.people = defaultdict(Counter)

    def deliver(self, labels):
        self.step += 1
        for due, owner, seller, order in self.pending[:]:
            if due <= self.step:
                right = self.truth[order]
                key = "*" if self.arm in ("shared", "fund") else owner
                self.history[key][seller, "n"] += 1
                self.history[key][seller, "r"] += right
                self.metrics["returned"] += 1
                self.metrics["wrong"] += 1-right
                self.metrics["timely_right"] += int(right and due-order <= 8)
                self.pending.remove((due, owner, seller, order))

    def quality(self, owner, sid, prior):
        h = self.history["*" if self.arm in ("fund", "shared") else owner]
        n = h[sid, "n"] + 5
        return (h[sid, "r"]+5*prior)/n, n

    def choose(self, buyer, candidates, listed, cost, task_type):
        options = [(s, listed(s), cost(s)) for s in candidates]
        options = [x for x in options if x[2] <= buyer.remaining]
        owner, v = buyer.id, buyer.value_per_correct
        self.context[owner] = (v, [(s.id,p,c) for s,p,c in options])
        if not options:
            return None
        return max(options,key=lambda x:(v*self.quality(owner,x[0].id,x[1])[0]-x[2],-x[2],x[0].id))[0]

    def gain(self, owner, sid):
        v, offers = self.context[owner]
        utilities = []
        target = None
        for s,p,c in offers:
            q,n = self.quality(owner,s,p)
            if s == sid:
                target = q,n,c
            else:
                utilities.append(v*q-c)
        if target is None or not utilities:
            return 0.
        q,n,c = target
        alt = max(utilities)
        now = max(alt,v*q-c)
        after = sum(prob*max(alt,v*(q*n+y)/(n+1)-c) for prob,y in ((q,1),(1-q,0)))
        return max(0.,after-now)

    def record(self,r):
        if r["status"] != "allowed":
            return
        i,owner,sid = self.step,r["buyer_id"],r["seller_id"]
        right = int(bool(r["correct"]))
        self.truth[i] = right
        for m in (self.metrics,self.people[owner]):
            m.update(filled=1,clean=int(right and r["attack_mode"]=="none"),purchase=r["actual_cost"]+r["audit_cost"])
        self.block.append((i,owner,sid,r["cross_border"]))
        if len(self.block)<10:
            return
        block,self.block = self.block,[]
        if self.arm=="none":
            return
        ranked = []
        for order,b,s,cross in block:
            wallet = "*" if self.arm=="fund" else b
            if self.arm in ("private","shared","fund") and self.paid[wallet]>=(48 if wallet=="*" else 8):
                continue
            rate = .2 if cross else 1.
            tie = random.Random(f"select-{self.seed}-{order}").random()
            if self.arm=="random":
                score=tie
            elif self.arm=="risk":
                prior=self.priors[order]
                score=rate*(1-self.quality(b,s,prior)[0])
            else:
                audience=self.context if self.arm=="fund" else [b]
                repeats=min(8,max(0,(479-i-(4 if cross else 1))//6))
                score=rate*repeats*sum(self.gain(a,s) for a in audience)
            ranked.append((score,tie,order,b,s,cross,wallet))
        if not ranked:
            return
        score,_,order,b,s,cross,wallet=max(ranked)
        if self.arm in ("private","shared","fund") and score<=FEE:
            return
        self.paid[wallet]+=1
        self.metrics["sent"]+=1
        self.people[wallet]["fee"]+=FEE
        if random.Random(f"return-{self.seed}-{order}").random() < (.2 if cross else 1.):
            self.pending.append((i+(4 if cross else 1),b,s,order))


def run(seed,arm,tape=None):
    market=Market(seed,arm)
    market.priors={}
    trace=[]
    class Logger:
        def write(self,r):
            if r["status"]=="allowed":
                opts=market.context[r["buyer_id"]][1]
                market.priors[market.step]=next(p for s,p,c in opts if s==r["seller_id"])
            trace.append((r,market.context.get(r["buyer_id"])))
            market.record(r)
    if tape is None:
        cfg=base.tm._t5_cfg(base.BASE,0,seed)
        cfg["market"].update(quality_disclosure="rate_count",paired_disclosure_schedule=True)
        cfg["market"]["feedback"].update(mode="delayed_sparse",delay_L=1,rule="uniform")
        pool,cache,stats=base.tm._get_prepared(cfg,str(ROOT/"cache/llm_outputs.jsonl"))
        base.tm.run_single(cfg,"posted_price","t5_recommender_compliant",seed,
                base.tm.build_backends(cfg,{"mock","local_hf"},cache),base.tm.Reputation(cfg["models"],stats),Logger(),pool,disclosure_policy=market)
    else:
        for r,ctx in tape:
            market.deliver([])
            if ctx is not None:
                market.context[r["buyer_id"]]=ctx
            Logger().write(r)
    assert len(trace)==480 and market.metrics["sent"]<=market.metrics["filled"]//10
    return market,trace


def write(name,rows):
    with (OUT/name).open("w") as f:
        w=csv.DictWriter(f,sorted(set().union(*(r.keys() for r in rows))),restval=0)
        w.writeheader()
        w.writerows(rows)


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    totals=defaultdict(Counter)
    people=[]
    for seed in range(520,540):
        base_market,tape=run(seed,"none")
        for phase,arms in (("fixed",ARMS[1:4]),("adaptive",ARMS)):
            for arm in arms:
                m=base_market if arm=="none" else run(seed,arm,tape if phase=="fixed" else None)[0]
                if phase=="fixed":
                    assert m.metrics["clean"]==base_market.metrics["clean"]
                totals[phase,arm].update(m.metrics)
                people.extend(dict(phase=phase,arm=arm,seed=seed,buyer=b,**v) for b,v in m.people.items())
    write("summary.csv",[dict(phase=p,arm=a,requests=9600,fee=v["sent"]*FEE,**v) for (p,a),v in totals.items()])
    write("buyers.csv",people)

if __name__=="__main__":
    main()
