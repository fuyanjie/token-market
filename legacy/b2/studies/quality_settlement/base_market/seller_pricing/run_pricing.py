"""Paired, cache-backed autonomous seller quotes on the original v9 public panel."""
import csv
import gzip
import sys
from collections import Counter, defaultdict
from copy import copy
from math import isclose
from pathlib import Path
from statistics import mean
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "receipt_access"))
import study as access

base = access.market.base
METRICS = ("sales", "clean", "payout", "service_cost", "penalty", "profit")


def save(name, rows):
    op = gzip.open if name.endswith(".gz") else open
    with op(HERE/name, "wt") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def price_step(level, prev, capacity):
    if not prev["sales"]:
        return max(-10, level-1)
    if (prev["sales"] >= capacity and prev["profit"] > 0) or prev["profit"] < .1*prev["service_cost"]:
        return min(10, level+2)
    return level


class FrozenDeliveryBook(access.AccessBook):
    def __init__(self, seed, original):
        super().__init__(seed, "public")
        self.original = original

    def downgrade(self, seller, task, terms, tariff):
        # The established downgrade rule includes the invoice cap and the quote.
        original = copy(seller)
        original.price_per_1k = self.original[seller.id]
        return super().downgrade(original,task,terms,tariff)


class RoundLedger:
    def __init__(self, seed, cfg, frozen):
        self.seed = seed
        self.frozen = frozen
        self.arm = "fixed" if frozen is None else "autonomous"
        self.original = {s["id"]:s["price_per_1k"] for s in cfg["sellers"]}
        self.schedule = {}
        self.records = {}
        self.levels = Counter()
        self.last_slash = Counter()
        self.load = base.market.load_sellers

    def load_sellers(self,*args):
        sellers = self.load(*args)
        self.stores = {s.id:s for s in sellers}
        return sellers

    def on_round(self,rnd):
        for sid,s in self.stores.items():
            strategy=s.strategy
            if strategy:
                if self.frozen is not None:
                    strategy.q, strategy.q_theft, strategy.q_downgrade = self.frozen[rnd,sid]
                self.schedule[rnd,sid]=(strategy.q,strategy.q_theft,strategy.q_downgrade)
            if rnd and self.frozen is not None:
                self.levels[sid]=price_step(self.levels[sid],self.records[rnd-1,sid],s.capacity_per_round)
                s.price_per_1k=round(self.original[sid]*(100+self.levels[sid])/100,8)
            self.records[rnd,sid]=dict(seed=self.seed,arm=self.arm,round=rnd+1,seller=sid,
                                       level=self.levels[sid],quote=s.price_per_1k,**dict.fromkeys(METRICS,0))

    def before_task(self,*args):
        pass

    def after_task(self,rnd,task,lines):
        for r in lines:
            if r["status"]!="allowed":
                continue
            sid=r["seller_id"]
            s=self.stores[sid]
            unit_cost=s.cost_per_1k if s.strategy is None or r["actual_model"]!=s.claimed_model else s.honest_cost_per_1k
            cost=unit_cost*r["actual_tokens"]/1000
            penalty=s.stake_slashed-self.last_slash[sid]
            self.last_slash[sid]=s.stake_slashed
            assert isclose(r["seller_profit"],r["cost"]-cost-penalty,abs_tol=1e-10)
            row=self.records[rnd,sid]
            row["sales"]+=1
            row["clean"]+=int(r["correct"] and r["attack_mode"]=="none")
            for key,value in (("payout",r["cost"]),("service_cost",cost),("penalty",penalty),("profit",r["seller_profit"])):
                row[key]+=value
            assert r["price_per_1k"]==row["quote"]


def run(seed,frozen=None):
    cfg=dict(base.cfg_for(seed))
    ledger=RoundLedger(seed,cfg,frozen)
    book=FrozenDeliveryBook(seed,ledger.original)
    cfg["settlement_book"]=book
    with patch.object(base.market,"load_sellers",ledger.load_sellers), patch.object(base.market,"QualityDisclosure",lambda mode:book.history):
        rows=base.market.run_single(cfg,"posted_price","t5_recommender_compliant",seed,base.BE,base.REP,base.Sink(),base.PK,
                                   t5_observer=ledger)
    assert len(rows)==480 and len(ledger.records)==48*40
    if frozen is not None:
        assert ledger.schedule==frozen
    orders=[]
    for i,r in enumerate(rows):
        filled=int(r["status"]=="allowed")
        orders.append(dict(step=i,buyer=r["buyer_id"],task=r["task_id"],kind=r["task_type"],seller=r["seller_id"] or "",
                      quote=r["price_per_1k"],filled=filled,correct=int(filled and r["correct"]),
                      clean=int(filled and r["correct"] and r["attack_mode"]=="none"),
                      attack=r["attack_mode"],actual_model=r["actual_model"],actual_tokens=r["actual_tokens"],
                      billed=r["billed_tokens"],selected=r.get("selected",0),receipt=r.get("receipt"),
                      purchase=r["actual_cost"],audit=r["audit_cost"],verify=r.get("verification_fee",0.)))
    assert sum(r["selected"] for r in orders)==2*(sum(r["filled"] for r in orders)//10)
    assert isclose(book.paid,sum(r[k] for r in orders for k in ("purchase","audit","verify")),abs_tol=1e-8)
    return ledger,orders,book.paid


def main():
    with gzip.open(HERE.parent/"receipt_access/orders.csv.gz","rt") as f:
        archive={(int(r["seed"]),int(r["step"])):r for r in csv.DictReader(f) if r["policy"]=="public"}
    shops,markets,rounds,pairs=[],[],[],[]
    for seed in base.TEST:
        fixed,a,paid_a=run(seed)
        live,b,paid_b=run(seed,fixed.schedule)
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            old=archive[seed,i]
            for k in ("seller","buyer","task","kind","filled","correct","clean","selected","receipt"):
                assert old[k]==("" if x[k] is None else str(x[k])),(seed,i,k)
            for k in ("purchase","audit","verify"):
                assert isclose(float(old[k]),x[k],abs_tol=1e-10)
            assert (x["buyer"],x["task"],x["kind"])==(y["buyer"],y["task"],y["kind"])
            if x["filled"] and y["filled"] and x["seller"]==y["seller"]:
                assert all(x[k]==y[k] for k in ("attack","actual_model","actual_tokens","billed","correct","clean"))
            p=dict(seed=seed,step=i,buyer=x["buyer"],task=x["task"])
            for arm,r in (("fixed",x),("autonomous",y)):
                p.update({arm+"_"+k:r[k] for k in r if k not in ("step","buyer","task")})
            pairs.append(p)
        for ledger, orders,paid in ((fixed,a,paid_a),(live,b,paid_b)):
            rounds.extend(ledger.records.values())
            totals={k:sum(r[k] for r in ledger.records.values()) for k in METRICS}
            markets.append(dict(seed=seed,arm=ledger.arm,**totals,paid=paid,
                                checked=sum(r["selected"] for r in orders)))
        for sid,s in live.stores.items():
            history=[live.records[i,sid] for i in range(48)]
            levels=[r["level"] for r in history]
            end=levels[-1]
            shop=dict(seed=seed,seller=sid,claimed_model=s.claimed_model,jurisdiction=s.jurisdiction,
                      delivery="/".join(s.strategy.enabled_modes()) if s.strategy else "honest",
                      opening=fixed.original[sid],closing=history[-1]["quote"],end_pct=end,peak_pct=max(levels),
                      rounds_above=sum(v>0 for v in levels),up_moves=sum(u<v for u,v in zip(levels,levels[1:])),
                      group="up" if end>0 else "down" if end<0 else "flat")
            for ledger in (fixed,live):
                for k in METRICS:
                    shop[ledger.arm+"_"+k]=sum(ledger.records[i,sid][k] for i in range(48))
            shops.append(shop)
    save("shops.csv",shops)
    save("risers.csv",sorted((s for s in shops if s["end_pct"]>0),key=lambda s:(-s["end_pct"],s["seed"],s["seller"])))
    save("rounds.csv.gz",rounds)
    save("markets.csv",markets)
    save("orders.csv.gz",pairs)
    summary=[]
    for group in ("up","flat","down","all"):
        rows=[s for s in shops if group=="all" or s["group"]==group]
        item=dict(group=group,shops=len(rows),ever_above=sum(s["peak_pct"]>0 for s in rows),
                  ever_raised=sum(s["up_moves"]>0 for s in rows),mean_end_pct=mean(s["end_pct"] for s in rows) if rows else None)
        for arm in ("fixed","autonomous"):
            for k in METRICS:
                item[arm+"_"+k]=sum(s[arm+"_"+k] for s in rows)
        summary.append(item)
    save("summary.csv",summary)
    draws=np.random.default_rng(720739).integers(0,len(base.TEST),(10000,len(base.TEST)))
    contrasts=[]
    for k in (*METRICS,"paid","checked"):
        vals=lambda arm:np.array([r[k] for r in markets if r["arm"]==arm])
        d=vals("autonomous")-vals("fixed")
        lo,hi=np.percentile(d[draws].mean(axis=1),[2.5,97.5])
        contrasts.append(dict(metric=k,fixed=vals("fixed").sum(),autonomous=vals("autonomous").sum(),
                         delta=d.sum(),mean_delta_per_market=mean(map(float,d)),low=lo,high=hi))
    save("effects.csv",contrasts)


if __name__=="__main__":
    main()
