"""Optional timely-proof contract on v9's cached 40-seller procurement panel."""
import csv
import gzip
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "receipt_access"))
import study as access

market = access.market
base = market.base
FEE = market.FEE
PREMIUM = 2 * FEE
PROOF_VALUE_SHARE = .10


class ContractBook(access.AccessBook):
    def __init__(self, seed, offer, premium=PREMIUM, corridors=None):
        super().__init__(seed, "public")
        self.premium = premium
        self.offer = offer
        self.corridors = {}
        for route, terms in (corridors or {}).items():
            rate, delay = terms["return_rate"], terms["delay"]
            if not 0 <= rate <= 1 or type(delay) is not int or delay < 0:
                raise ValueError(f"Invalid receipt parameters for {route}: {terms}")
            self.corridors[route] = (rate, delay)
        self.reservation = None
        self.records = {}
        self.maturity = defaultdict(list)
        self.observations = defaultdict(list)
        self.history_checks = defaultdict(Counter)
        self.escrow = 0.

    def receipt_terms(self, origin, destination):
        if origin == destination:
            return 1., 0
        if self.corridors:
            return self.corridors[f"{origin}->{destination}"]
        return .2, 4

    def terms(self, task, buyer, seller, audit):
        t = super().terms(task, buyer, seller, audit)
        t["v"], t["delay"] = self.receipt_terms(buyer.jurisdiction, seller.jurisdiction)
        return t

    def admit(self, i, buyer, t):
        # Buyers can fall back to an ordinary order if they cannot fund the premium.
        cash = self.budget - self.paid - self.held - self.escrow
        required = t["limit"] - FEE + (FEE if len(self.batch) < 2 else 0.)
        if min(cash-required, buyer.remaining-t["limit"]) < -1e-10:
            return False
        pos = len(self.batch)
        cross = buyer.jurisdiction != t["seller"].jurisdiction
        cell = self.history_checks[cross, pos]
        p_timely = (cell["timely"] + 1) / (cell["selected"] + 2)
        # The earliest full-batch close is public: at most one new order per step.
        if 9-pos + t["delay"] > 8:
            p_timely = 0.
        sid = t["seller"].id
        n = self.history.count[sid]
        p_right = (self.history.right[sid]+1)/(n+2)
        p = p_timely*p_right
        # The buyer compares to the ordinary 2/10 lottery before any reservation.
        gain = .8*p*PROOF_VALUE_SHARE*buyer.value_per_correct - p*self.premium - .8*FEE
        available = self.offer and self.reservation is None
        t.update(reserve=available and gain>0 and
                 min(cash-required, buyer.remaining-t["limit"])+1e-10>=self.premium,
                 available=available, predicted=p, net_value=gain)
        return True

    def trade(self, i, buyer, t, correct, revealed, actual, rec):
        protected = t["reserve"]
        detail = dict(position=len(self.batch)+1,available=int(t["available"]), protected=int(protected),
                      predicted=t["predicted"], net_value=t["net_value"], retained=0., refund=0.)
        self.records[i] = detail
        if protected:
            self.reservation = i
            buyer.spent += self.premium
            self.escrow += self.premium
            self.maturity[i+9].append((i,buyer,rec))
        super().trade(i,buyer,t,correct,revealed,actual,rec)

    def close(self, step):
        order = list(range(10))
        random.Random(f"verify-{self.seed}-{self.blocks}").shuffle(order)
        selected = order[:2]
        if self.reservation is not None:
            reserved = next(j for j,t in enumerate(self.batch) if t.index==self.reservation)
            selected = [reserved,next(j for j in order if j!=reserved)]
        for j,t in enumerate(self.batch):
            buyer,task,seller,correct,cost,rec = self.private.pop(t.index)
            rec["close"] = step
            if j not in selected:
                buyer.spent -= FEE
                continue
            self.paid += FEE
            self.fees += FEE
            rec.update(selected=1,verification_fee=FEE)
            rate, delay = self.receipt_terms(buyer.jurisdiction, seller.jurisdiction)
            if self.receipt_draw[t.index] < rate:
                due = step + delay
                rec["receipt"] = due
                self.events[max(step+1,due)].append(market.Label(t.index,due,task,buyer,seller,correct,cost))
            timely = rec["receipt"] is not None and rec["receipt"]<=rec["expiry"]
            self.observations[max(step+1,rec["expiry"]+1)].append(((t.cross,j),int(timely)))
        self.reservation = None
        self.batch = []
        self.held = 0.
        self.blocks += 1

    def advance(self, i):
        super().advance(i)
        for key,timely in self.observations.pop(i,[]):
            self.history_checks[key].update(selected=1,timely=timely)
        for index,buyer,rec in self.maturity.pop(i,[]):
            earned = rec["receipt"] is not None and rec["receipt"]<=rec["expiry"] and rec["correct"]
            self.escrow -= self.premium
            if earned:
                self.paid += self.premium
                self.records[index]["retained"] = self.premium
            else:
                buyer.spent -= self.premium
                self.records[index]["refund"] = self.premium

    def finish(self, n):
        for i in range(n,n+9):
            self.advance(i)
        assert not self.maturity and abs(self.escrow)<1e-10
        super().finish(n)


def run(seed, offer, *, premium=PREMIUM, cfg=None, backends=None, rep=None):
    cfg = dict(cfg if cfg is not None else base.cfg_for(seed))
    corridors = cfg.get("procurement_panel", {}).get("receipt_corridors")
    if corridors is not None:
        expected = {f"{b}->{s}" for b in {r["jurisdiction"] for r in cfg["buyers"]}
                    for s in {r["jurisdiction"] for r in cfg["sellers"]} if b != s}
        if set(corridors) != expected:
            raise ValueError(f"Expected receipt corridors {sorted(expected)}, got {sorted(corridors)}")
    book = ContractBook(seed, offer, premium, corridors)
    cfg["settlement_book"] = book
    old = base.market.QualityDisclosure
    base.market.QualityDisclosure = lambda mode: book.history
    try:
        rows = base.market.run_single(cfg,"posted_price","t5_recommender_compliant",seed,backends or base.BE,rep or base.REP,base.Sink(),base.PK)
    finally:
        base.market.QualityDisclosure = old
    result = []
    for i,r in enumerate(rows):
        filled = int(r["status"]=="allowed")
        receipt = r.get("receipt")
        proof = int(receipt is not None and receipt<=r["expiry"] and r["correct"])
        correct = int(filled and r["correct"])
        clean = int(correct and r["attack_mode"]=="none")
        detail = book.records.get(i,{})
        protected = detail.get("protected",0)
        retained = detail.get("retained",0.)
        refund = detail.get("refund",0.)
        assert math.isclose(protected*premium,retained+refund) and math.isclose(retained,protected*proof*premium)
        result.append(dict(seed=seed,arm="optional" if offer else "ordinary",step=i,task=r["task_id"],buyer=r["buyer_id"],
                     seller=r["seller_id"],model=r["actual_model"] if filled else "",filled=filled,cross=int(filled and r["cross_border"]),kind=r["task_type"],
                     correct=correct,clean=clean,selected=r.get("selected",0),receipt=receipt,proof=proof,close=r.get("close"),expiry=r.get("expiry"),
                     position=detail.get("position",0),available=detail.get("available",0),protected=protected,
                     predicted=detail.get("predicted"),net_value=detail.get("net_value"),retained=retained,refund=refund,
                     purchase=r["actual_cost"],audit=r["audit_cost"],verify=r.get("verification_fee",0.),
                     paid=r["actual_cost"]+r["audit_cost"]+r.get("verification_fee",0.)+retained))
    assert math.isclose(sum(r["paid"] for r in result),book.paid,abs_tol=1e-8)
    filled = [r for r in result if r["filled"]]
    for i in range(0,len(filled),10):
        block = filled[i:i+10]
        assert sum(r["selected"] for r in block)==2*(len(block)==10)
        assert sum(r["protected"] for r in block)<=1
        assert all(r["selected"] for r in block if r["protected"] and len(block)==10)
    return result


def save(name,rows):
    opener = gzip.open if name.endswith(".gz") else open
    with opener(HERE/name,"wt") as f:
        writer=csv.DictWriter(f,list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    with gzip.open(HERE.parent/"receipt_access/orders.csv.gz","rt") as f:
        ref = {(int(r["seed"]),int(r["step"])):r for r in csv.DictReader(f) if r["policy"]=="public"}
    all_rows,markets = [],[]
    effects=defaultdict(Counter)
    for s in base.TEST:
        a,b=run(s,False),run(s,True)
        for x,y in zip(a,b,strict=True):
            old=ref[s,x["step"]]
            assert (x["task"],x["buyer"])==(y["task"],y["buyer"])==(old["task"],old["buyer"])
            for key in ("seller","filled","selected","correct","clean","receipt","proof"):
                assert old[key]==("" if x[key] is None else str(x[key])),(s,x["step"],key)
            assert all(math.isclose(x[k],float(old[k]),abs_tol=1e-10) for k in ("purchase","audit","verify"))
            path=("same" if x["seller"]==y["seller"] else "switch") if x["filled"] and y["filled"] else (
                "gained" if y["filled"] else "lost" if x["filled"] else "neither")
            effects[path].update(requests=1,proof=y["proof"]-x["proof"],clean=y["clean"]-x["clean"])
        for rows in (a,b):
            all_rows.extend(rows)
            for area in ("all","cross"):
                group=[r for r in rows if area=="all" or r["cross"]]
                m=dict(seed=s,arm=rows[0]["arm"],area=area)
                for k in ("filled","clean","correct","selected","proof","available","protected","paid","verify","retained","refund"):
                    m[k]=sum(r[k] for r in group)
                m["protected_proof"]=sum(r["protected"]*r["proof"] for r in group)
                markets.append(m)
    save("orders.csv.gz",all_rows)
    save("markets.csv",markets)
    save("paths.csv",[dict(path=k,**v) for k,v in effects.items()])
    total=defaultdict(Counter)
    for r in markets:
        total[r["arm"],r["area"]].update({k:v for k,v in r.items() if k not in ("seed","arm","area")})
    save("summary.csv",[dict(arm=a,area=z,**m) for (a,z),m in total.items()])
    intervals=[]
    draws=np.random.default_rng(20261203).integers(0,len(base.TEST),(10000,len(base.TEST)))
    for z in ("all","cross"):
        for k in ("filled","clean","proof"):
            delta=np.array([r[k] for r in markets if r["area"]==z and r["arm"]=="optional"])-np.array(
                           [r[k] for r in markets if r["area"]==z and r["arm"]=="ordinary"])
            lo,hi=np.percentile(delta[draws].mean(axis=1)/4.8,[2.5,97.5])
            intervals.append(dict(area=z,metric=k,delta=int(delta.sum()),per100=delta.mean()/4.8,lo=lo,hi=hi))
    save("effects.csv",intervals)


if __name__=="__main__":
    main()
