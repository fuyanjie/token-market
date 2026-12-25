"""Local single-purchase benchmark. Run with --policy module:function for a custom buyer."""
import argparse, csv, importlib, itertools, random, sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parents[2]))
from scripts.run_tier_contracts import (ROOT, load_long_tasks, read_panel, materialize, load_config,
    load_buyers, load_sellers, ComplianceEngine, CrossBorderGateway, candidate_sellers, write_csv)

class Offer(NamedTuple):
    shop: str
    country: str
    model: str
    cap: int
    price: float
    prior: float
    pooled: float

class Receipt(NamedTuple):
    order: int
    due: int
    shop: str
    difficulty: int
    cap: int
    correct: "int | None"
    breach: "int | None"

class View(NamedTuple):
    step: int
    buyer: str
    country: str
    question: str
    difficulty: int
    balance: float
    offers: tuple
    receipts: tuple

def choose(view, rule):
    def rank(o):
        if rule == 'price':
            value = 1
        elif rule == 'fixed':
            value = o.pooled
        else:
            shop = [r for r in view.receipts if r.shop == o.shop]
            similar = [r for r in shop if r.correct is not None and r.difficulty == view.difficulty and r.cap == o.cap]
            value = (5*o.prior + sum(r.correct for r in similar))/(5+len(similar))
            if rule in ('reputation','paced') and o.cap > 256:
                exposed = [r for r in shop if r.cap > 256 and r.breach is not None]
                value *= 1-sum(r.breach for r in exposed)/(5+len(exposed))
        if rule == 'paced':
            return (-value, o.price, o.shop, o.cap)
        return (-value/o.price, o.price, o.shop, o.cap)
    if rule == 'paced' and view.offers:
        remaining = 8 - view.step//6
        ceiling = max(round(view.balance*4000)//remaining,
                      min(round(o.price*4000) for o in view.offers))
        return min((o for o in view.offers if round(o.price*4000)<=ceiling),key=rank)
    return min(view.offers,key=rank,default=None)

def score(rows):
    good = sum(r['filled'] and r['correct'] and not r['breach'] for r in rows)
    return dict(requests=len(rows),filled=sum(r['filled'] for r in rows),
        seven=sum(r['model']=='7B' for r in rows),spent=sum(round(10*r['units']) for r in rows)/4000, breach=sum(r['breach'] for r in rows),
        good=good, per100=100*good/len(rows))

def main(custom=None, *, tasks=None, cache_dir=None, seeds=range(520,540), out=D, masked=False, external=None, decision=choose, risk_replay=False, audit_selector=None, split=False, seven_tenths=20, schedule=None, unlimited=False, warning_probe=False, scheduled_rule='reputation'):
    rates={(int(r['difficulty']),r['model'],int(r['tier'])):int(r['success'])/int(r['total'])
           for r in csv.DictReader(open(D.parent/'real_rates.csv'))}
    base={(m,k):a*v for m,a in [('3B',1),('7B',2)] for k,v in [(256,2),(512,3),(1024,4)]}
    def reference(efficient):
        return sum(24*100*base[max(base,key=lambda o:(rates[(d,*o)]/(base[o] if efficient else 1),-base[o]))] for d in (4,5))
    budgets={'tight':reference(True)*3//4,'wide':reference(False)}
    assert budgets == {"tight":12600,"wide":24000}
    if not external: print({k:v/400 for k,v in budgets.items()})
    cfg=materialize(load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    buyers=load_buyers(cfg)
    gate=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
    if tasks is None: tasks=load_long_tasks(str(ROOT/'data/long_tasks.jsonl'))
    truth={(r['task'],r['model'],r['delivered']):int(r['correct']) for r in read_panel(tasks,cache_dir)}
    assert len(truth)==288 and len(buyers)==6
    rules=['price','fixed','quality','reputation','paced'] if not (custom or external) else ['custom']
    if risk_replay: rules=["reputation","confirmed","combined"]
    if audit_selector: rules=["confirmed","backfill","priority"]
    if split: rules=["backfill","priority"]
    ledger=[]; markets=[]; groups=defaultdict(list)
    cases=itertools.product(seeds,budgets,['timely','sparse'],rules)
    if schedule:cases=((s,'wide','sparse',scheduled_rule) for s in seeds)
    for seed,budget,feedback,rule in cases:
        if custom:
            mod,func=custom.split(':')
            buyer=getattr(importlib.reload(importlib.import_module(mod)),func)
        shops=load_sellers(cfg); bills={}; bad=set(); model={}
        rng=random.Random(f'tier-sellers-{seed}')
        for m in ('3B','7B'):
            pool=[s for s in shops if s.claimed_model==f'Qwen/Qwen2.5-{m}-Instruct']
            assert len(pool)==24
            bad.update(rng.sample([s.id for s in pool],6))
            for s,f in zip(pool,random.Random(f'price-{seed}-{m}').sample(range(88,112),24)):
                model[s.id]=m
                for k in (256,512,1024):bills[s.id,k]=base["3B",k]*f*(seven_tenths if m=="7B" else 10)
        active={s.id:s for s in shops if s.id in model}
        if unlimited:
            for seller in active.values(): seller.capacity_per_round=len(tasks)
        aliases=dict(zip(active,random.Random(f"alias-{seed}").sample(list(active),len(active)))) if masked else {}
        wallet={b.id:10*budgets[budget]//6 for b in buyers}
        checks=set(random.Random(f'audit-{seed}').sample(range(48),19))
        queue={}
        pending=defaultdict(list);visible=[];rows=[]
        context=dict(seed=seed,budget=budget,feedback=feedback,rule=rule)
        sequence=schedule(seed) if schedule else range(len(tasks))
        for j,idx in enumerate(sequence):
            t=tasks[idx]
            if j%10==0:
                for s in shops:s.reset_round()
            visible.extend(pending.pop(j,[]))
            b=buyers[idx%6];offers=[]
            for s in candidate_sellers(b,list(active.values()),t,True,gate.would_allow).sellers:
                m=model[s.id]
                for k in (256,512,1024):
                    units=bills[s.id,k]
                    if units<=wallet[b.id]:
                        offers.append(Offer(s.id,s.jurisdiction,m,k,units/4000,rates[t.difficulty,m,k],
                                            (rates[4,m,k]+rates[5,m,k])/2))
            view=View(j,b.id,b.jurisdiction,t.question,t.difficulty,wallet[b.id]/4000,tuple(offers),tuple(visible))
            if masked:
                mapping={o._replace(shop=aliases[o.shop]):o for o in offers}
                view=view._replace(offers=tuple(sorted(mapping)),receipts=tuple(
                    r._replace(shop=aliases[r.shop]) for r in visible))
            o=external(view) if external else buyer(view) if custom else decision(view,rule)
            if risk_replay:
                o, shadow, alerts = o
                shadow = mapping.get(shadow)
            if masked and o is not None: o=mapping[o]
            row=dict(**context,step=j,item=t.task_id,buyer=b.id,visible=len(visible),filled=0,shop='',model='',cap=0,actual=0,units=0,correct=0,breach=0,due='')
            if o is not None:
                if o not in offers:raise ValueError('ineligible offer')
                active[o.shop].used_this_round+=1
                units=bills[o.shop,o.cap];wallet[b.id]-=units
                actual=max(256,o.cap//2) if o.shop in bad else o.cap
                correct=truth[t.task_id,o.model,actual];breach=int(actual!=o.cap)
                row.update(filled=1,shop=o.shop,model=o.model,cap=o.cap,actual=actual,units=(units//10 if units%10==0 else units/10),correct=correct,breach=breach)
                slow=feedback=='sparse' and o.country!=b.jurisdiction
                if not audit_selector and j in checks and (not slow or random.Random(f'audit-return-{seed}-{j}').random()<.2):
                    due=j+(4 if slow else 1)
                    row['due']=due
                    pending[due].append(Receipt(j,due,o.shop,t.difficulty,o.cap,correct,breach))
            if risk_replay:
                flagged={s for s in active if aliases[s] in alerts}
                changed=shadow!=o
                shadow_bad=bool(shadow and shadow.cap>256 and shadow.shop in bad)
                shadow_good=bool(shadow and not shadow_bad and truth[t.task_id,shadow.model,shadow.cap])
                assert not changed or (shadow.shop in flagged and shadow.cap>256)
                row.update(true_alerts=" ".join(sorted(flagged & bad)),
                           false_alerts=" ".join(sorted(flagged-bad)),
                           changed=int(changed),shadow_shop=shadow.shop if shadow else "",
                           shadow_cap=shadow.cap if shadow else 0,shadow_bad=int(shadow_bad),
                           shadow_good=int(shadow_good))
            if warning_probe:
                neutral=decision(view,'quality')
                if masked and neutral is not None: neutral=mapping[neutral]
                flagged={r.shop for r in visible if r.breach}
                assert neutral==o or neutral.shop in flagged
                breach0=bool(neutral and neutral.cap>256 and neutral.shop in bad)
                good0=bool(neutral and not breach0 and truth[t.task_id,neutral.model,neutral.cap])
                row.update(neutral_shop=neutral.shop if neutral else '',neutral_cap=neutral.cap if neutral else 0,
                           neutral_bad=int(breach0),neutral_good=int(good0),warnings=' '.join(sorted(flagged)))
            rows.append(row)
            if audit_selector:
                row.update(slot="",audit_score=0)
                if o is not None:
                    if split:
                        pending[j+1].append(Receipt(j,j+1,o.shop,t.difficulty,o.cap,correct,None))
                    queue[j]=(o.shop,o.cap,o.country!=b.jurisdiction)
                if j in checks and queue and (rule!="confirmed" or j in queue):
                    i,signal=audit_selector(queue,visible,model,rates,rule,j)
                    shop,cap,cross=queue.pop(i)
                    target=rows[i]
                    target.update(slot=j,audit_score=signal)
                    slow=feedback=="sparse" and cross
                    if not slow or random.Random(f'audit-return-{seed}-{i}').random()<.2:
                        due=j+(4 if slow else 1)
                        target['due']=due
                        pending[due].append(Receipt(i,due,shop,tasks[sequence[i]].difficulty,cap,
                                                    None if split else target['correct'],target['breach']))
        if audit_selector and rule!="confirmed":
            assert sum(r["slot"]!="" for r in rows)==19
        assert min(wallet.values())>=0 and len(rows)==48
        assert all(r['visible']==sum(int(x['due']!='' and x['due']<=r['step'])+int(split and x['filled'] and x['step']<r['step']) for x in rows) for r in rows)
        ledger.extend(rows);markets.append(dict(**context,**score(rows)))
        groups[budget,feedback,rule].extend(rows)
    summary=[]
    for (b,f,r),rows in groups.items():
        metrics=score(rows)
        summary.append(dict(budget=b,feedback=f,rule=r,**{k:round(v/(1 if k=='per100' else 20),4) for k,v in metrics.items()}))
    summary.sort(key=lambda r:(r['budget'],r['feedback'],-r['good']))
    for name,data in [('orders',ledger),('markets',markets),('summary',summary)]:
        write_csv(out/(('custom_' if custom or external else '')+name+'.csv'),data)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--policy')
    main(parser.parse_args().policy)
