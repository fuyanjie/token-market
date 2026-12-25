"""Paired quality-settlement experiment. Run with numpy and PyYAML installed."""
import csv
import gzip
import importlib.util
import json
import multiprocessing as mp
import os
import random
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import mean

import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2]
sys.path.insert(0, str(SOURCE))
os.chdir(SOURCE)
from tokenmarket.config import load_config
from tokenmarket.roster import materialize
from tokenmarket.sim import build_backends, prepare
from tokenmarket.sellers import Reputation
from tokenmarket.tasks import sample_run_tasks
from tokenmarket.buyers import load_buyers

OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
driver = HERE / "market_sim.py"
spec = importlib.util.spec_from_file_location("tokenmarket.quality_market", driver)
market = importlib.util.module_from_spec(spec)
spec.loader.exec_module(market)
BASE = load_config("configs/v1.0/scale.yaml")
BASE["roster"]["resample_per_seed"] = True
BASE["market"].update(quality_disclosure="tier", paired_disclosure_schedule=True,t5_fixed_audit=True)
PK, cache, stats, _ = prepare(materialize(BASE,700),cache_path="cache/llm_outputs.jsonl",log=lambda *a:None)
BE = build_backends(BASE, {"local_hf","mock"}, cache)
REP = Reputation(BASE["models"],stats)
CAL = range(700,710)
TEST = range(720,740)
LOCK = {}
class Sink:
    def write(self,row): pass

class Book:
    def __init__(self, seed, contract, v, delay, bonus, fee, budget, fixed=None, credit=False, route=None, pct=95, direct=False):
        self.contract, self.v, self.delay = contract, v, delay
        self.bonus, self.fee, self.fixed = bonus, fee, fixed
        self.budget, self.credit, self.route, self.pct, self.direct = budget, credit, route, pct, direct
        self.paid = self.held = self.peak = 0.
        self.pending = defaultdict(list)
        self.block = {}
        self.snap = {}
        self.draw = [random.Random(f"receipt-{seed}-{i}").random() for i in range(480)]
    def terms(self,task,buyer,seller,audit):
        cross = buyer.jurisdiction != seller.jurisdiction
        v, delay = (self.v,self.delay) if cross or self.contract in ("A","ref") else (1.,0)
        fee = self.fee if cross else (min(self.fee,0.05*LOCK.get("u",0)))
        cap = LOCK.get(f"cap{self.pct}",{}).get(str(task.difficulty),1e6)
        fixed = self.bonus * v * LOCK.get("q_cross" if cross else "q_home",0)
        add = fixed if self.contract=="B" else self.bonus if self.contract=="C" else 0.
        return dict(v=v,delay=delay,fee=fee,cap=cap,add=add,
                    path=("direct" if self.direct or not cross else "local"),limit=cap+audit+fee+add)
    def admit(self,i,buyer,t):
        if self.fixed or self.contract=="ref": return True
        req=t["limit"]
        if self.budget-self.paid-(0 if self.credit else self.held)+1e-10 < req:
            self.block[i]="pending" if self.budget-self.paid>=req else "pool"
            return False
        if buyer.remaining+1e-10 < req:
            self.block[i]="buyer"
            return False
        return True
    def downgrade(self,s,task,t,tariff):
        vals=[]
        for model,cost,loss in ((s.claimed_model,s.honest_cost_per_1k,0),
                                (s.actual_model,s.cost_per_1k,LOCK["penalty_expect"])):
            a=LOCK["profiles"][model][str(task.difficulty)]
            revenue=sum(w*min(t["cap"]/(1+tariff),s.price_per_1k*n/1000) for n,w in a["lengths"])
            quality=self.bonus*t["v"]*a["q"] if self.contract=="C" else 0.
            vals.append(revenue-cost*a["tokens"]/1000-loss+quality)
        return vals[1]>vals[0]
    def trade(self,i,buyer,t,correct,revealed,actual,rec):
        add=t["add"]
        self.paid+=actual+t["fee"]
        buyer.spent+=t["fee"]+add
        if self.contract=="B":
            self.paid+=add
        bonus=add if self.contract=="C" and correct and revealed else 0.
        rec.update(path=t["path"],v=t["v"],verification_fee=t["fee"],fixed_fee=add if self.contract=="B" else 0.,
                   earned=bonus,receipt=i+t["delay"] if revealed else None,expiry=i+8)
        if self.contract=="C":
            self.held+=add
            due=i+(t["delay"] if revealed else 8)
            self.pending[due].append((buyer,add,bonus))
            self.advance(i)
        self.peak=max(self.peak,self.held)
    def advance(self,i):
        for buyer,held,paid in self.pending.pop(i,[]):
            self.held-=held
            self.paid+=paid
            buyer.spent-=held-paid
    def snapshot(self,i):
        return dict(block=self.block.get(i,''),paid=self.paid,held=self.held)
    def finish(self,n):
        for i in range(n,n+9): self.advance(i)
        assert not self.pending and abs(self.held)<1e-7
        assert self.credit or self.paid<=self.budget+1e-7

@lru_cache(None)
def cfg_for(seed):
    return materialize(BASE,seed)
def run(seed,contract,v=.2,delay=1,b=0,fee=0,wide=False,fixed=None,credit=False,route=None,pct=95,direct=False):
    cfg=dict(cfg_for(seed))
    cfg["market"]=dict(cfg["market"],feedback=dict(mode="delayed_sparse",delay_L=delay,reveal_prob=v))
    book=Book(seed,contract,v,delay,b*LOCK.get("u",0),fee*LOCK.get("u",0),
              float("inf") if wide or fixed or contract=="ref" else LOCK["K"],fixed,credit,route,pct,direct)
    cfg["settlement_book"]=book
    rows=market.run_single(cfg,"posted_price","t5_recommender_compliant",seed,BE,REP,Sink(),PK)
    assert len(rows)==480
    served=[r for r in rows if r["status"]=="allowed"]
    actual=sum(r["actual_cost"]+r["audit_cost"]+r["verification_fee"]+r["fixed_fee"]+r["earned"] for r in served)
    assert abs(book.paid-actual)<1e-7
    return rows,book

def calibrate():
    by_diff=defaultdict(list)
    examples=defaultdict(list)
    area=defaultdict(list)
    bills=[]
    spends=[]
    for seed in CAL:
        rows,book=run(seed,"ref")
        spends.append(book.paid)
        for r in rows:
            if r["status"]!="allowed": continue
            bills.append(r["actual_cost"])
            by_diff[str(r["difficulty"])].append(r["actual_cost"])
            area[r["cross_border"]].append(int(r["correct"]))
        for task in sample_run_tasks(PK,load_buyers(BASE),480,seed):
            for m in stats:
                res=BE["local_hf"].solve(task,m,None,1,None)
                examples[m,task.difficulty].append((res.reasoning_tokens,int(res.answer==task.gold)))
    profiles={}
    for m in stats:
        all_obs=sum([obs for (model,d),obs in examples.items() if model==m],[])
        global_lengths=Counter(n for n,q in all_obs)
        profiles[m]={}
        for d in by_diff:
            obs=examples[m,int(d)]
            lengths=Counter(n for n,q in obs)
            for n,k in global_lengths.items(): lengths[n]+=5*k/len(all_obs)
            denom=len(obs)+5
            weights=[(n,k/denom) for n,k in lengths.items()]
            profiles[m][d]=dict(q=(sum(q for n,q in obs)+5*mean(q for n,q in all_obs))/denom,
                                tokens=sum(n*w for n,w in weights),lengths=weights)
    return dict(u=mean(bills),K=.75*mean(spends),q_cross=mean(area[True]),q_home=mean(area[False]),
                profiles=profiles,penalty_expect=.1*BASE["fraud"]["detect_prob"]*BASE["fraud"]["penalty"],
                **{f"cap{p}":{d:float(np.percentile(x,p)) for d,x in by_diff.items()} for p in (95,99)})

def metrics(rows,book):
    served=[r for r in rows if r["status"]=="allowed"]
    clean=lambda r: bool(r["correct"] and r["attack_mode"]=="none")
    return dict(fill=len(served),clean=sum(map(clean,served)),correct=sum(r["correct"] for r in served),
                cost=book.paid,peak=book.peak,bonus=sum(r["earned"] for r in served),
                wrong_contract_bonus=sum(r["earned"] for r in served if r["attack_mode"]!="none"),
                unseen=sum(r["correct"] and r["receipt"] is None for r in served),
                pending=sum(v=="pending" for v in book.block.values()),eligible=sum(r["target"] for r in served),
                downgrade=sum(r["downgrade"] for r in served),fees=sum(r["verification_fee"] for r in served),
                tokens=sum(r["actual_tokens"] for r in served),profit=sum(r["seller_profit"]+r["fixed_fee"]+r["earned"] for r in served),
                cached=sum(r["backend"]=="local_hf" for r in served),mock=sum(r["backend"]=="mock" for r in served),
                cap_hits=sum(r["cap_hit"] for r in served),cross=sum(r["cross_border"] for r in served),
                cross_clean=sum(clean(r) for r in served if r["cross_border"]),
                cross_cert=sum(r["receipt"] is not None for r in served if r["cross_border"]))
GRID=(0,.5,1,2,4)
SERVICES=[(.2,.05)]+[(.8,x) for x in (.05,.1,.25,.5)]
def select(seed):
    return {(v,f,b):metrics(*run(seed,"C",v,4,b,f))["clean"] for v,f in SERVICES for b in GRID}
KEYS="task_id seller_id status rule_id difficulty cross_border backend attack_mode correct target downgrade actual_tokens cap_hit actual_cost audit_cost earned fixed_fee verification_fee receipt expiry path block paid held".split()
def test(seed):
    summary=[]
    with gzip.open(OUT/f"orders_{seed}.jsonl.gz","wt",compresslevel=3) as log:
        def go(name,*args,**kw):
            rows,book=run(seed,*args,**kw)
            summary.append(dict(seed=seed,arm=name,**metrics(rows,book)))
            for r in rows:
                log.write(json.dumps([name]+[r.get(k) for k in KEYS],separators=(',',':'))+'\n')
            return rows
        reference=go("reference","ref")
        e1b=go("E1_B","B",1,0,1,.05,fixed=reference)
        e1c=go("E1_C","C",1,0,1,.05,fixed=reference)
        assert [(r["seller_id"],r["status"]) for r in e1b]==[(r["seller_id"],r["status"]) for r in reference]
        go("A","A")
        for l in (0,4):
            for v in (.2,1):
                for c in ("B","C"):
                    go(f"E2_{c}_{l}_{v}",c,v,l,1,.05)
        match=go("direct_matched","C",.2,4,1,.05,direct=True)
        go("credit","C",.2,4,1,.05,credit=True)
        go("fixed_delayed","C",1,4,1,.05,fixed=reference)
        go("cap99","C",.2,4,1,.05,pct=99)
        for v,f in SERVICES:
            b=LOCK["selected"][f"{v}_{f}"]
            go(f"E3_{v}_{f}","C",v,4,b,f)
        for c in ("B","C"):
            go(f"zero_{c}",c,.2,4,0,.05)
    return summary

def main():
    global LOCK
    LOCK=calibrate()
    print("Calibration",LOCK["u"],LOCK["K"],flush=True)
    ctx=mp.get_context("fork")
    with ctx.Pool(6) as executor: scores=executor.map(select,CAL)
    means={key:mean(x[key] for x in scores) for key in scores[0]}
    LOCK["selected"]={f"{v}_{f}":max(GRID,key=lambda b:(means[v,f,b],-b)) for v,f in SERVICES}
    LOCK["calibration_clean"]={str(k):v for k,v in means.items()}
    (OUT/"calibration.json").write_text(json.dumps(LOCK,indent=2))
    print("Selected",LOCK["selected"],flush=True)
    (OUT/"schema.json").write_text(json.dumps(["arm"]+KEYS))
    with ctx.Pool(6) as executor: groups=executor.map(test,TEST)
    rows=sum(groups,[])
    with (OUT/"markets.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print("Completed",len(rows),"market conditions",flush=True)
if __name__=="__main__":main()
