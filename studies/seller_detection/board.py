"""Task 3: frozen mid-market seller screening."""
import csv, random, sys
from collections import Counter, defaultdict
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'market94_quality_history'))
from fee_quote import prepare_panel, panel, ROOT, HERE

class Tape(panel.Market):
    def record(self,row):
        super().record(row)
        if getattr(self,'last_submission',(-1,None))[0]==self.step:
            self.submissions[self.last_submission[1]]=self.step

def rank(shops,volume,visible,seed,rule):
    counts=defaultdict(Counter)
    for e in visible:
        c=counts[e['shop']]
        if e['kind']=='correct':
            c['labels']+=1
            c['excess']+=e['prior']-e['value']
        else:
            c['checks']+=1
            c['flags']+=e['value']
    rows=[]
    for s in shops:
        c=counts[s]
        error=max(0,c['excess']/(5+c['labels']))
        risk=c['flags']/(5+c['checks'])
        score={'random':(0,0),'volume':(volume[s],0),'error':(error,0),
               'identity':(risk,0),'combined':(risk,error)}[rule]
        rows.append(dict(shop=s,volume=volume[s],labels=c['labels'],checks=c['checks'],flags=c['flags'],
                         primary=score[0],secondary=score[1],tie=random.Random(f't3-{seed}-{s}').random()))
    return sorted(rows,key=lambda x:(x['primary'],x['secondary'],x['tie']),reverse=True)[:10]

def run(seed):
    old,pool,backends,settings=prepare_panel()
    cfg=panel.materialize(panel.load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    hist=cfg['model_type_history']=old['model_type_history']
    cfg['seller_contracts']['quote_input_fee']=True
    shops=tuple(s['id'] for s in cfg['sellers'])
    Tape.submissions={}
    previous=panel.Market
    panel.Market=Tape
    orders=[]
    def record(i,r,good):
        filled=r['status']=='allowed'
        swap=filled and r['claimed_model']!=r['actual_model']
        tier=filled and 'downgrade' in r['attack_mode'] and not swap
        orders.append(dict(seed=seed,step=i,item=r['task_id'],buyer=r['buyer_id'],shop=r['seller_id'] if filled else '',
            cross=r['cross_border'],model=r['claimed_model'],type=r['task_type'],correct=int(bool(r['correct'])),
            identity=r['swap_detected'],swap=int(swap),tier=int(tier),good=int(good)))
    try:
        _,v=panel.evaluate(cfg,pool,backends,seed,'risk',1.,settings,True,record)
    finally:
        panel.Market=previous
    assert len(shops)==94 and len(orders)==480 and len(Tape.submissions)==v['paid_verifications']
    if 520<=seed<540:
        original=next(r for r in csv.DictReader(open(HERE/'real128.csv')) if int(r['seed'])==seed and r['mode']=='real')
        assert v['filled']==int(original['filled']) and v['qualified']==int(original['good'])
        assert abs(v['purchase']+v['verification_fee']-float(original['spent']))<1e-8
        assert sum(r['tier'] for r in orders)==int(original['hits'])
    for r in orders:r['sent']=Tape.submissions.get(r['step'],'')
    volume=Counter(r['shop'] for r in orders[:240] if r['shop'])
    after=Counter(r['shop'] for r in orders[240:] if r['shop'])
    swaps=Counter(r['shop'] for r in orders[240:] if r['swap'])
    tiers=Counter(r['shop'] for r in orders[240:] if r['tier'])
    targets=set(swaps)|set(tiers)
    honest={s["id"] for s in cfg["sellers"] if not s.get("strategy") and s.get("contract_type") in (None,"honest")}
    assert not targets.intersection(honest)
    ledger=[];lists=[];scores=[]
    for mode,p,lag in [('full',1,1),('late',1,4),('sparse',.2,1),('both',.2,4)]:
        visible=[]
        for r in orders[:240]:
            i=r['step']
            for kind,sent,val,salt in [('correct',r['sent'],r['correct'],'return'),
                                       ('identity',i,r['identity'],'audit-return')]:
                if sent=='' or val is None or not r['shop']:continue
                due=sent+(lag if r['cross'] else 1)
                if due>240 or (r['cross'] and random.Random(f'{salt}-{seed}-{i}').random()>=p):continue
                h=hist[r['model']][r['type']]
                visible.append(dict(seed=seed,mode=mode,shop=r['shop'],step=i,sent=sent,due=due,
                                    kind=kind,value=int(val),prior=h['correct']/h['verified']))
        ledger.extend(visible)
        for rule in ('random','volume','error','identity','combined'):
            picks=rank(shops,volume,visible,seed,rule)
            selected={r['shop'] for r in picks}
            assert len(selected)==10
            ctx=dict(seed=seed,mode=mode,rule=rule)
            for j,row in enumerate(picks,1):
                s=row['shop']
                lists.append(dict(**ctx,rank=j,**row,honest=int(s in honest),future=after[s],swaps=swaps[s],tiers=tiers[s]))
            scores.append(dict(**ctx,hit=len(selected&targets),false=len((selected&set(after))-targets),
                honest_false=len(selected&honest&set(after)),miss=len(targets-selected),unknown=len(selected-set(after)),swap_hit=len(selected&set(swaps)),
                tier_hit=len(selected&set(tiers)),covered=sum(swaps[s]+tiers[s] for s in selected)))
    return orders,ledger,lists,scores

def write(name,rows):
    with open(D/(name+'.csv'),'w',newline='') as f:
        w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)

if __name__=='__main__':
    with ProcessPoolExecutor(6) as ex: results=list(ex.map(run,range(520,540)))
    for i,name in enumerate(('orders','visible','lists','markets')):
        rows=[r for result in results for r in result[i]]
        write(name,rows)
    groups=defaultdict(list)
    for r in rows:
        assert r['hit']+r['false']+r['unknown']==10
        groups[r['mode'],r['rule']].append(r)
    write('summary',[dict(mode=m,rule=a,**{k:sum(x[k] for x in g)/20 for k in list(g[0])[3:]})
                     for (m,a),g in groups.items()])
