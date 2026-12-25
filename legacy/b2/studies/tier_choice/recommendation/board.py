"""Task 2: paired recommendation snapshots and first-shop outage."""
import csv, json, random, sys
from collections import defaultdict
from pathlib import Path
D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[2]))
from studies.tier_choice.buyer_board.board import (
    ROOT, View, Offer, Receipt, load_config, materialize, load_buyers, load_sellers,
    CrossBorderGateway, ComplianceEngine, candidate_sellers, load_long_tasks, read_panel, write_csv)

caps = (256,512,1024)
conditions = {'full':(1,1),'late':(1,4),'sparse':(.2,1),'both':(.2,4)}
rules = ('price','quality','reputation','complement')

def history(tasks):
    h = ROOT/'studies/dual_service'
    ids = {r['id']:r['question'].strip() for r in map(json.loads,open(h/'orders.jsonl')) if r['split']=='history'}
    assert len(ids)==48 and not set(ids.values()) & {t.question.strip() for t in tasks}
    wins = defaultdict(set)
    for m in ('3B','7B'):
        for k in caps:
            files = (h/'outputs'/m.lower()).glob('*.jsonl') if k==1024 else (D.parent/'real_history').glob(f'{m}_{k}_*.jsonl')
            seen=set()
            for file in files:
                for r in map(json.loads,open(file)):
                    i=r['pool_task_id']
                    if i in ids:
                        assert i not in seen and r['max_new_tokens']==k
                        seen.add(i)
                        if int(r['correct']): wins[r['difficulty'],m,k].add(i)
            assert seen==set(ids)
    for r in csv.DictReader(open(D.parent/'real_rates.csv')):
        assert len(wins[int(r['difficulty']),r['model'],int(r['tier'])])==int(r['success'])
    return wins

def rank(view,k=3,*,rule='reputation',wins=None):
    evidence=defaultdict(list)
    for r in view.receipts: evidence[r.shop].append(r)
    values={}
    for o in view.offers:
        rs=evidence[o.shop]
        matches=[r for r in rs if r.cap==o.cap and r.difficulty==view.difficulty]
        q=(5*o.prior+sum(r.correct for r in matches))/(5+len(matches))
        exposed=[r for r in rs if r.cap>256]
        reliability=1-sum(r.breach for r in exposed)/(5+len(exposed)) if o.cap>256 else 1
        value=0 if rule=='price' else q if rule=='quality' else q*reliability
        values[o]=(value,reliability)
    chosen=[]; covered=set()
    def key(o):
        value,reliability=values[o]
        gain=0
        if chosen and rule=='complement':
            gain=len(wins[view.difficulty,o.model,o.cap]-covered)*reliability
        return (-gain,-value,o.price,o.shop,o.cap)
    while values and len(chosen)<k:
        pick=min(values,key=key)
        chosen.append(pick)
        if rule=='complement': covered.update(wins[view.difficulty,pick.model,pick.cap])
        values={o:v for o,v in values.items() if o.shop!=pick.shop}
    return chosen

def main():
    cfg=materialize(load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    gate=CrossBorderGateway(ComplianceEngine.from_config(cfg),cfg)
    buyers=load_buyers(cfg)
    tasks=load_long_tasks(str(ROOT/'data/long_tasks.jsonl'))
    wins=history(tasks)
    truth={(r['task'],r['model'],r['delivered']):int(r['correct']) for r in read_panel(tasks)}
    ref={(int(r['seed']),r['budget'],int(r['step'])):r for r in csv.DictReader(open(D.parent/'buyer_board/orders.csv'))
         if r['rule']=='fixed' and r['feedback']=='timely'}
    assert len(ref)==1920 and len(truth)==288
    groups=defaultdict(list)
    for seed in range(520,540):
        stores=load_sellers(cfg)
        rng=random.Random(f'tier-sellers-{seed}')
        shops={}; bad=set(); prices={}
        for m,a in [('3B',1),('7B',2)]:
            pool=[s for s in stores if s.claimed_model==f'Qwen/Qwen2.5-{m}-Instruct']
            assert len(pool)==24
            bad.update(rng.sample([s.id for s in pool],6))
            for s,f in zip(pool,random.Random(f'price-{seed}-{m}').sample(range(88,112),24)):
                shops[s.id]=s
                prices[s.id]=[(m,k,a*v*f) for k,v in zip(caps,(2,3,4))]
        for budget,total in [('tight',12600),('wide',24000)]:
            wallets={b.id:total//6 for b in buyers}
            receipts=defaultdict(list)
            for j,t in enumerate(tasks):
                if j%10==0:
                    for s in shops.values(): s.reset_round()
                b=buyers[j%6]
                offers=tuple(Offer(s.id,s.jurisdiction,m,k,u/400,len(wins[t.difficulty,m,k])/24,
                                   (len(wins[4,m,k])+len(wins[5,m,k]))/48)
                    for s in candidate_sellers(b,list(shops.values()),t,True,gate.would_allow).sellers
                    for m,k,u in prices[s.id] if u<=wallets[b.id])
                def outcome(o):
                    actual=max(256,o.cap//2) if o.shop in bad else o.cap
                    return truth[t.task_id,o.model,actual],int(actual!=o.cap)
                for cond in conditions:
                    visible=tuple(sorted((r for r in receipts[cond] if r.due<=j),key=lambda r:(r.due,r.order)))
                    view=View(j,b.id,b.jurisdiction,t.question,t.difficulty,wallets[b.id]/400,offers,visible)
                    for rule in rules:
                        picks=rank(view,rule=rule,wins=wins)
                        assert len(set(o.shop for o in picks))==len(picks)==min(3,len(set(o.shop for o in offers)))
                        row=dict(seed=seed,budget=budget,condition=cond,rule=rule,step=j,item=t.task_id,buyer=b.id,
                                 balance=view.balance,visible=len(visible),candidates=len(offers),n=len(picks))
                        for i in range(1,4):
                            o=picks[i-1] if i<=len(picks) else None
                            c,x=outcome(o) if o else (0,0)
                            for name,val in zip(('shop','country','model','cap','price','correct','breach','good'),
                                                (*(o[:5] if o else ('','','',0,0)),c,x,c*(1-x))):
                                row[name+str(i)]=val
                        groups[budget,cond,rule].append(row)
                r=ref[seed,budget,j]
                assert r['item']==t.task_id and r['buyer']==b.id
                if not int(r['filled']):
                    assert not offers
                    continue
                o=next(o for o in offers if o.shop==r['shop'] and o.cap==int(r['cap']))
                assert round(o.price*400)==int(r['units']) and outcome(o)==(int(r['correct']),int(r['breach']))
                wallets[b.id]-=int(r['units'])
                shops[o.shop].used_this_round+=1
                if r['due']:
                    draw=random.Random(f'audit-return-{seed}-{j}').random()
                    for cond,(p,delay) in conditions.items():
                        if o.country==b.jurisdiction: p,delay=1,1
                        if draw<p: receipts[cond].append(Receipt(j,j+delay,o.shop,t.difficulty,o.cap,*outcome(o)))
    summary=[]
    for (b,f,r),rows in groups.items():
        n=len(rows)
        assert n==960
        count=lambda field:sum(x[field] for x in rows)
        valid=sum(x['n']>0 for x in rows)
        covered=sum(any(x['good'+str(i)] for i in (1,2,3)) for x in rows)
        summary.append(dict(budget=b,condition=f,rule=r,requests=n,valid=valid,three=sum(x['n']==3 for x in rows),
            first=count('good1'),first_pct=100*count('good1')/n,breach_pct=100*count('breach1')/valid,
            price=count('price1')/valid,coverage_pct=100*covered/n,second=count('good2'),second_pct=100*count('good2')/n,
            rescued=sum(x['good2'] and not x['good1'] for x in rows),lost=sum(x['good1'] and not x['good2'] for x in rows)))
    write_csv(D/'orders.csv',[x for rows in groups.values() for x in rows])
    write_csv(D/'summary.csv',summary)

if __name__=='__main__': main()
