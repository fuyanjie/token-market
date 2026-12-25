"""Fixed-price service contracts for mixed subject, math-generation and code demand."""
import argparse
import csv
import gzip
import json
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from run_tier_contracts import (ROOT, ComplianceEngine, CrossBorderGateway, candidate_sellers, load_buyers,
                                load_config, load_long_tasks, load_sellers, materialize, read_panel)
from tokenmarket.country_market import CountryContracts
from tokenmarket.tasks import Task

NAMES = {f"Qwen/Qwen2.5-{m}B-Instruct": m for m in ("0.5","1.5","3","7")}
MC_PRICE = {"0.5":1,"1.5":2,"3":3,"7":5}
LONG_PRICE = {"3":1,"7":2}
CODE_PRICE = {"3":3,"7":5}
WALLET = 88


def read_inputs(subjects):
    def records(p):
        return [json.loads(line) for line in p.read_text().splitlines()]
    opts = {m:{r["id"]:r["pred"] for r in records(subjects/"preds"/(m+".jsonl"))} for m in MC_PRICE}
    hist = {(r["rule"],r["domain"]):{m:float(r[m]) for m in MC_PRICE}
            for r in csv.DictReader((subjects/"historical_estimates.csv").open())}
    labels, orders = {}, []
    for row in records(subjects/"items.jsonl"):
        if row["split"]=="test":
            key=row["id"]
            orders.append(("choice",key,row["domain"],""))
            labels.update({(key,m,0):int(opts[m][key]==row["gold"]) for m in MC_PRICE})
    tasks=load_long_tasks(str(ROOT/"data/long_tasks.jsonl"))
    for task in tasks:
        for m in LONG_PRICE:
            orders.append(("long",task.task_id,task.task_type,m))
    for row in read_panel(tasks):
        labels[row["task"],row["model"][:-1],row["delivered"]]=row["correct"]
    for r in csv.DictReader((subjects/"code_orders/paired.csv").open()):
        orders.append(("code",r["id"],"code",r["selected"]))
        labels.update({(r["id"],m,0):int(r["accepted"+m]) for m in CODE_PRICE})
    assert len(orders)==280 and len(set(orders))==280
    return orders,hist,labels


def panel(job):
    seed,rule,terms,tier,subjects,out=job
    orders,hist,labels=read_inputs(subjects)
    cfg=materialize(load_config(str(ROOT/"configs/seller_contracts/market94.yaml")))
    cfg["country_market"].update(buy_required_terms=bool(terms),authorize_fallback=bool(terms))
    stores=load_sellers(cfg)
    eligible=[s for s in stores if s.claimed_model in NAMES]
    assert len(stores)==94 and len(eligible)==82
    buyers=load_buyers(cfg)
    balances={b.id:WALLET for b in buyers}
    book=CountryContracts(cfg,seed)
    engine=ComplianceEngine.from_config(cfg)
    gateway=CrossBorderGateway(engine,cfg)
    order_rng=random.Random(f"mixed-orders-{seed}")
    order_rng.shuffle(orders)
    downgrade=set()
    for model in LONG_PRICE:
        shops=[s.id for s in eligible if NAMES[s.claimed_model]==model]
        assert len(shops)==24
        downgrade.update(random.Random(f"mixed-cap-{seed}-{model}").sample(shops,6))
    ledger=[]
    reserve=book.rules["input_price_per_1k"]*book.rules["extra_input_tokens"]/1000
    for i,(kind,key,domain,requested) in enumerate(orders):
        buyer=buyers[i%len(buyers)]
        if i%10==0:
            for s in eligible:
                s.reset_round()
        book.advance(i)
        mix=buyer.sensitivity_mix
        sensitivity=order_rng.choices(list(mix),weights=list(mix.values()))[0]
        flags=["specific_consent"] if order_rng.random()<buyer.consent_rate else []
        task=Task(key,domain,1,"",0,buyer.id,sensitivity,flags)
        pre=candidate_sellers(buyer,eligible,task,True,gateway.would_allow)
        offers=book.offers(buyer,pre.sellers)
        prices={"choice":MC_PRICE,"long":LONG_PRICE,"code":CODE_PRICE}[kind]
        options=[]
        for s in offers:
            m=NAMES[s.claimed_model]
            if requested and m!=requested:
                continue
            price=prices[m]*(book.quote(s)/s.price_per_1k)
            if price+reserve>balances[buyer.id]+1e-8:
                continue
            quality=hist[rule,domain][m] if kind=="choice" else 0.
            options.append((round(8*quality-price,8),random.Random(f"mixed-shop-{seed}-{i}-{s.id}").random(),s,price))
        row=dict(seed=seed,rule=rule,protect=terms,down_cap=tier,step=i,buyer=buyer.id,origin=buyer.jurisdiction,
                 kind=kind,item=key,domain=domain,requested=requested,sensitivity=sensitivity,consent=int(bool(flags)),
                 seller="",country="",model="",delivered_cap="",status="no_offer",filled=0,correct=0,qualified=0,
                 down=0,breach=0,extra=0.,paid=0.)
        if options:
            _,_,s,price=max(options,key=lambda x:x[:2])
            m=NAMES[s.claimed_model]
            row.update(seller=s.id,country=s.jurisdiction,model=m,status="stopped")
            s.used_this_round+=1
            if book.execute(i,s,buyer,task,engine):
                extra=book.settle(i,buyer,s,task,engine)
                balances[buyer.id]-=price+extra
                cap=(tier if s.id in downgrade else 1024) if kind=="long" else 0
                correct=labels[key,m,cap]
                path=book.paths[i,s.id]
                breach=bool(book.audit[i]["contract_breach"] or path["location_breach"] or path["terms_breach"])
                down=kind=="long" and cap<1024
                row.update(status="filled",filled=1,correct=correct,delivered_cap=cap or "",down=int(down),
                           breach=int(breach),extra=extra,qualified=int(correct and not (breach or extra or down)),paid=price+extra)
        ledger.append(row)
    assert min(balances.values())>=-1e-8
    with gzip.open(out/f"{seed}_{rule}_{terms}_{tier}.csv.gz","wt",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(ledger[0]));w.writeheader();w.writerows(ledger)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--subjects",type=Path,required=True)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--seeds",type=int,nargs="+",required=True)
    ap.add_argument("--workers",type=int,required=True)
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    from run_expanded_suite import available
    cores,idle,limit=available()
    workers=min(limit,args.workers)
    jobs=[(*j,args.subjects,args.out) for j in product(args.seeds,("overall","subject"),(0,1),(1024,512,256))]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for _ in pool.map(panel,jobs):
            pass
    (args.out/"run.json").write_text(json.dumps(dict(seeds=args.seeds,arms=12,requests_per_arm_seed=280,
        jobs=len(jobs),cpu_cores=cores,initial_idle=idle,workers=workers),indent=2))
