"""Reassign existing audit slots to already completed orders."""
from tier import read, D, HERE, ROOT, panel, rank, write, Counter, defaultdict
from board import prepare_panel
from tokenmarket.strategic import IdentityCheckDetector
import random

def choose(queue, received, policy, slot, expected=None):
    if policy=='original':
        return slot
    def key(i):
        shop,level,local=queue[i]
        hard=level==3
        priority = hard and policy in ('missing','wait') and local and received[shop]==0
        if policy=='wait' and expected.get(shop,0)>slot:
            priority=False
        return hard, priority, i
    return max(queue,key=key)

def main(batch=""):
    fresh=batch=="validation"
    prefix="validation_" if fresh else ""
    _,pool,*_=prepare_panel()
    difficulty={t.task_id:t.difficulty for t in pool}
    cfg=panel.materialize(panel.load_config(str(ROOT/'configs/seller_contracts/market94.yaml')))
    detector=IdentityCheckDetector(cfg['fraud']['detect_prob'])
    shops={s['id']:s for s in cfg['sellers']}
    honest={s for s,c in shops.items() if not c.get('strategy') and c.get('contract_type') in (None,'honest')}
    limits={(r['seed'],int(r['step'])):r for r in read(HERE/'real128_orders.csv') if r['mode']=='real'}
    orders=defaultdict(dict)
    for r in read(D/(prefix+'orders.csv')):orders[r['seed']][int(r['step'])]=r
    labels=defaultdict(list)
    for e in read(D/(prefix+'visible.csv')):
        if e['kind']=='correct':
            assert int(e['due'])<=240
            labels[e['seed'],e['mode']].append(dict(e,value=int(e['value']),prior=float(e['prior'])))
    baseline=defaultdict(list)
    for r in read(D/'tier_lists.csv'):
        if r['arm']=='with_cap':baseline[r['seed'],r['mode']].append(r['shop'])
    audits=[];details=[];groups=defaultdict(Counter)
    assert len(shops)==94 and len(orders)==20
    for seed,o in orders.items():
        assert set(o)==set(range(480))
        pre=[o[i] for i in range(240)]
        post=[o[i] for i in range(240,480) if o[i]['shop']]
        active={r['shop'] for r in post}
        tier={r['shop'] for r in post if int(r['tier'])}
        swap={r['shop'] for r in post if int(r['swap'])}
        untested={r['shop'] for r in pre if int(r['tier'])}-{r['shop'] for r in pre if int(r['tier']) and r['identity']}
        volume=Counter(r['shop'] for r in pre)
        for mode,p,delay in [('full',1,1),('late',1,4),('sparse',.2,1),('both',.2,4)]:
            old=set(baseline[seed,mode])
            nine=(tier-old)&untested
            for policy in (('original','missing','wait') if batch else ('original','hard','missing')):
                expected={}
                ctx=dict(seed=seed,mode=mode,policy=policy)
                queue={};received=Counter();pending=defaultdict(list)
                visible=list(labels[seed,mode])
                checked=set();warn=set()
                for j in range(241):
                    for s,local,identity,low in pending[j]:
                        if local:received[s]+=1
                        if low:warn.add(s)
                        visible.append(dict(shop=s,kind='identity',value=int(identity or low)))
                    if j==240:break
                    r=o[j]
                    if r['shop']:
                        queue[j]=(r['shop'],difficulty[r['item'].split('_')[-1]],r['model'].startswith('Qwen/'))
                    if not r['identity']:continue
                    i=choose(queue,received,policy,j,expected)
                    s,level,local=queue.pop(i)
                    r=o[i]
                    identity=(r['identity']=='True' if r['identity'] else
                        detector.detect(bool(int(r['swap'])),random.Random(f'identity-extra-{seed}-{i}')))
                    proof=limits.get((seed,i))
                    low=bool(proof and int(proof['actual'])<int(proof['ordered']))
                    if fresh:
                        low=bool(int(r['tier']))  # simulator selected the 128-cap backend
                    assert low==bool(int(r['tier'])) and i<=j
                    if low:checked.add(s)
                    cross=r['cross']=='True'
                    returns=not cross or random.Random(f'audit-return-{seed}-{i}').random()<p
                    due=j+(delay if cross else 1)
                    if local:expected[s]=max(expected.get(s,0),due)
                    if returns:pending[due].append((s,local,identity,low))
                    audits.append(dict(**ctx,slot=j,order=i,shop=s,difficulty=level,prior_caps=received[s],
                        due=due if returns else '',visible=int(returns and due<=240),identity=int(identity),cap_flag=int(low)))
                picks=rank(tuple(shops),volume,visible,int(seed),'combined')
                ids=[r['shop'] for r in picks]
                if policy=='original':
                    if fresh:
                        old=set(ids)
                        nine=(tier-old)&untested
                    else:assert ids==baseline[seed,mode]
                new=set(ids)
                assert len(new)==10
                for s in sorted(new|old|tier|swap):
                    details.append(dict(**ctx,shop=s,old=int(s in old),rank=ids.index(s)+1 if s in new else '',
                        nine=int(s in nine),checked_low=int(s in checked),warn=int(s in warn),tier=int(s in tier),
                        swap=int(s in swap),honest=int(s in honest),active=int(s in active)))
                groups[mode,policy].update(nine=len(nine),rescued=len(nine&new),proof_rescue=len(nine&new&warn),
                    s07=int('s07' in new&tier),s28=int('s28' in new&tier),lost=len((old-new)&tier),
                    swap_miss=len(swap-new),swap_lost=len((old-new)&swap),honest_false=len(new&honest&active),
                    false=len((new&active)-tier-swap),unknown=len(new-active))
    if not fresh:assert all(c['nine']==9 for c in groups.values())
    if batch:
        if not fresh:
            for file,records in [('audits',audits),('shops',details)]:
                before=[r for r in read(D/('allocation_'+file+'.csv')) if r['policy']!='hard']
                after=[{k:str(v) for k,v in r.items()} for r in records if r['policy']!='wait']
                assert before==after
        for r in details:r['previously_unchecked']=r.pop('nine')
        for c in groups.values():c['previously_unchecked']=c.pop('nine')
        write(batch+'_audits',audits)
        write(batch+'_shops',details)
        write(batch+'_summary',[dict(mode=m,policy=p,**c) for (m,p),c in groups.items()])
        return
    write('allocation_audits',audits)
    write('allocation_shops',details)
    write('allocation_summary',[dict(mode=m,policy=p,**c) for (m,p),c in groups.items()])

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--batch',choices=['development','validation'],default='')
    main(parser.parse_args().batch)
