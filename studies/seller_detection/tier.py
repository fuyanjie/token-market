"""Paired replay of delivered identity checks with an execution-cap field."""
import csv
from collections import Counter, defaultdict
from board import D, HERE, ROOT, panel, rank, write

def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))

def main():
    cfg=panel.materialize(panel.load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    cap=int(cfg['backends']['local_hf']['max_new_tokens'])
    shops={s['id']:s for s in cfg['sellers']}
    assert cap==256 and len(shops)==94
    honest={i for i,s in shops.items() if not s.get('strategy') and s.get('contract_type') in (None,'honest')}
    limits={(r['seed'],r['step']):r for r in read(HERE/'real128_orders.csv') if r['mode']=='real'}
    orders=defaultdict(dict)
    for r in read(D/'orders.csv'):
        orders[r['seed']][int(r['step'])]=r
    assert len(orders)==20 and all(set(o)==set(range(480)) for o in orders.values())
    base=defaultdict(list)
    for r in read(D/'lists.csv'):
        if r['rule']=='combined':base[r['seed'],r['mode']].append(r['shop'])
    events=defaultdict(list)
    receipts=[]
    for e in read(D/'visible.csv'):
        seed,mode,i=e['seed'],e['mode'],int(e['step'])
        assert i<=int(e['sent'])<int(e['due'])<=240
        s=e['shop']
        r=orders[seed][i]
        assert r['shop']==s
        flag=False
        if e['kind']=='identity':
            ordered=actual=None
            if shops[s]['backend']=='local_hf':
                ordered=actual=cap
                if shops[s].get('contract_type')=='tier':
                    proof=limits[seed,str(i)]
                    assert (proof['shop'],proof['task'],proof['model'])==(s,r['item'],r['model'])
                    ordered,actual=int(proof['ordered']),int(proof['actual'])
                flag=actual<ordered
            assert flag==bool(int(r['tier']))
            receipts.append(dict(**e,ordered=ordered,executed=actual,cap_warning=int(flag)))
        events[seed,mode].append((dict(e,prior=float(e['prior']),value=int(e['value'])),flag))
    scores=[];lists=[]
    assert len(events)==80
    for (seed,mode),pairs in events.items():
        o=orders[seed]
        volume=Counter(o[i]['shop'] for i in range(240))
        warnings=Counter(e['shop'] for e,flag in pairs if flag)
        for arm in ('original','with_cap'):
            visible=[dict(e,value=1) if flag and arm=='with_cap' else e for e,flag in pairs]
            picks=rank(tuple(shops),volume,visible,int(seed),'combined')
            ids=[p['shop'] for p in picks]
            if arm=='original':assert ids==base[seed,mode]
            chosen=set(ids)
            assert len(chosen)==10
            future=[o[i] for i in range(240,480) if o[i]['shop']]
            active={r['shop'] for r in future}
            tier={r['shop'] for r in future if int(r['tier'])}
            swap={r['shop'] for r in future if int(r['swap'])}
            false=(chosen&active)-tier-swap
            ctx=dict(seed=seed,mode=mode,arm=arm)
            for j,p in enumerate(picks,1):
                s=p['shop']
                lists.append(dict(**ctx,rank=j,**p,cap_warnings=warnings[s] if arm=='with_cap' else 0,
                    future_tier=int(s in tier),future_swap=int(s in swap),active=int(s in active),honest=int(s in honest)))
            scores.append(dict(**ctx,tier_hit=len(chosen&tier),tier_miss=len(tier-chosen),
                swap_hit=len(chosen&swap),swap_miss=len(swap-chosen),honest_false=len(false&honest),
                false=len(false),unknown=len(chosen-active)))
    write('tier_receipts',receipts)
    write('tier_lists',lists)
    write('tier_markets',scores)
    groups=defaultdict(list)
    for r in scores:groups[r['mode'],r['arm']].append(r)
    write('tier_summary',[dict(mode=m,arm=a,**{k:sum(r[k] for r in g)/20 for k in list(g[0])[3:]})
                         for (m,a),g in groups.items()])

if __name__=='__main__':main()
