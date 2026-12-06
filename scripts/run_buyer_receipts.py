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


class AuditInbox:
    """Delayed results of paid identity and length checks across task types."""

    def __init__(self, seed, *, check_all_hard=False, preserve_equal=False, equal_kind=None, shared=False, warnings_only=False):
        self.warnings_only = warnings_only
        self.public_flags = Counter()
        self.seen_orders = set()
        self.shared = shared
        self.seed = seed
        self.check_all_hard = check_all_hard or preserve_equal
        self.preserve_equal = preserve_equal
        self.equal_kinds = (equal_kind,) if isinstance(equal_kind, str) else equal_kind
        self.pending = defaultdict(list)
        self.count = Counter()
        self.flags = Counter()
        self.delivered = []
        self.hard_count = Counter()
        self.hard_flags = Counter()
        self.reconsidered = []

    def send(self, order, buyer, shop, cross, identity, length, difficulty=None):
        if identity is None and length is None:
            return
        if cross and random.Random(f"audit-return-{self.seed}-{order}").random() >= .2:
            return
        due = order + (4 if cross else 1)
        receipt = dict(order=order, due=due, buyer=buyer, seller=shop, identity=identity, length=length)
        if difficulty is not None:
            receipt["difficulty"] = difficulty
        self.pending[due].append(receipt)

    def key(self, buyer, shop):
        return (None if self.shared else buyer), shop

    def deliver(self, step):
        for receipt in self.pending.pop(step, []):
            if self.warnings_only:
                if receipt["order"] in self.seen_orders:
                    continue
                self.seen_orders.add(receipt["order"])
            key = self.key(receipt["buyer"], receipt["seller"])
            self.count[key] += 1
            flagged = bool(receipt["identity"] or receipt["length"])
            self.flags[key] += flagged
            if self.warnings_only and flagged:
                self.public_flags[receipt["seller"]] += 1
            if receipt.get("difficulty") == 3:
                self.hard_count[key] += 1
                self.hard_flags[key] += flagged
            self.delivered.append(receipt)

    def discount(self, buyer, shop):
        key = self.key(buyer, shop)
        # Use the same five-observation shrinkage as correctness. Unknown shops get no penalty.
        extra = self.public_flags[shop] - self.flags[key] if self.warnings_only else 0
        return (self.flags[key] + extra) / (5 + self.count[key] + extra)

    def replacement_risk(self, buyer, shop, reference_risk):
        key = self.key(buyer, shop)
        hard_risk = (self.hard_flags[key] + 5 * reference_risk) / (5 + self.hard_count[key])
        return max(self.discount(buyer, shop), hard_risk)

    def evidence(self, buyer, shop):
        key = self.key(buyer, shop)
        return self.count[key], self.flags[key], self.hard_count[key], self.hard_flags[key]

    def hard_risk(self, buyer, shop):
        key = self.key(buyer, shop)
        # Start at one warning in six observations. Only hard receipts dilute this prior.
        estimate = (1 + self.hard_flags[key]) / (6 + self.hard_count[key])
        return max(self.discount(buyer, shop), estimate)


class Market:
    def __init__(self, seed, arm, *, risk_receipts_by_type=False, audit_inbox=None):
        self.seed, self.arm = seed, arm
        self.audit_inbox = audit_inbox
        self.by_type = arm == "risk" and risk_receipts_by_type
        self.order_types = {}
        self.step = -1
        self.pending, self.block = [], []
        self.context, self.truth = {}, {}
        self.history = defaultdict(Counter)
        self.metrics, self.paid = Counter(), Counter()
        self.people = defaultdict(Counter)

    def deliver(self, labels):
        self.step += 1
        if self.audit_inbox is not None:
            self.audit_inbox.deliver(self.step)
        for due, owner, seller, order in self.pending[:]:
            if due <= self.step:
                right = self.truth[order]
                h = self.receipt_history(owner, self.order_types.get(order))
                h[seller, "n"] += 1
                h[seller, "r"] += right
                self.metrics["returned"] += 1
                self.metrics["wrong"] += 1-right
                self.metrics["timely_right"] += int(right and due-order <= 8)
                self.pending.remove((due, owner, seller, order))

    def receipt_history(self, owner, task_type):
        audience = "*" if self.arm in ("fund", "shared") else owner
        return self.history[(audience, task_type) if self.by_type else audience]

    def quality(self, owner, sid, prior, task_type=None):
        h = self.receipt_history(owner, task_type)
        n = h[sid, "n"] + 5
        return (h[sid, "r"]+5*prior)/n, n

    def choose(self, buyer, candidates, listed, cost, task_type, *, difficulty=None):
        options = [(s, listed(s), cost(s)) for s in candidates]
        options = [x for x in options if x[2] <= buyer.remaining]
        owner, v = buyer.id, buyer.value_per_correct
        self.context[owner] = (v, [(s.id,p,c) for s,p,c in options])
        if not options:
            return None
        estimates = [(s, self.quality(owner, s.id, p, task_type)[0], c) for s, p, c in options]
        inbox = self.audit_inbox

        def best(risk):
            def score(option):
                shop, q, price = option
                return v * (q * (1 - risk(shop.id))) - price, -price, shop.id
            return max(estimates, key=score)[0]

        if inbox is None:
            return best(lambda sid: 0)
        proposed = best(lambda sid: inbox.discount(owner, sid))
        if difficulty != 3:
            return proposed
        original = best(lambda sid: 0)
        if not inbox.check_all_hard and proposed.id == original.id:
            return proposed
        reference_risk = inbox.discount(owner, original.id)

        def switch_risk(sid):
            if inbox.check_all_hard:
                return inbox.hard_risk(owner, sid)
            if sid == original.id:
                return reference_risk
            return inbox.replacement_risk(owner, sid, reference_risk)

        chosen = best(switch_risk)
        event = dict(step=self.step, buyer=owner, original=original.id, original_risk=reference_risk)
        if inbox.preserve_equal:
            event["discounted_winner"] = chosen.id
        if inbox.preserve_equal and (inbox.equal_kinds is None or task_type in inbox.equal_kinds):
            evidence = inbox.evidence(owner, chosen.id)
            estimates = [x for x in estimates if inbox.evidence(owner, x[0].id) == evidence]
            if inbox.warnings_only:
                risk = switch_risk(chosen.id)
                estimates = [x for x in estimates if switch_risk(x[0].id) == risk]
            chosen = best(lambda sid: 0)
        recorded = [("proposed", proposed), ("chosen", chosen)]
        if inbox.check_all_hard:
            recorded.append(("first", original))
        for label, shop in recorded:
            key = inbox.key(owner, shop.id)
            event.update({label: shop.id, label + "_hard_count": inbox.hard_count[key],
                          label + "_hard_flags": inbox.hard_flags[key], label + "_risk": switch_risk(shop.id)})
        inbox.reconsidered.append(event)
        return chosen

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
        if self.by_type:
            self.order_types[i] = r["task_type"]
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
                q, _ = self.quality(b, s, prior, self.order_types.get(order))
                score = rate * (1 - q)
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
        self.last_submission = (i, order)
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
