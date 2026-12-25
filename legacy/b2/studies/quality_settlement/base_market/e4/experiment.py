import csv,gzip,json,sys
from collections import Counter
from pathlib import Path
from statistics import mean
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import run as base
from tokenmarket.disclosure import QualityDisclosure
base.LOCK=json.loads((base.OUT/'calibration.json').read_text())
def save(name,rows):
    with (D/name).open('w') as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
class Routing(QualityDisclosure):
    def evaluate(self,mode,buyer,options,task_type=None):
        actual=super().evaluate('tier' if linked else 'listing',buyer,options,task_type)
        self.context=(buyer,options,task_type)
        Book.disclosure=self
        return actual
    def repeat_effect(self,sid):
        buyer,options,kind=self.context
        self.count[sid]+=1
        failed=super().evaluate('tier',buyer,options,kind)
        self.right[sid]+=1
        passed=super().evaluate('tier',buyer,options,kind)
        self.right[sid]-=1
        self.count[sid]-=1
        return int(passed==sid)-int(failed==sid)
class Book(base.Book):
    def downgrade(self,s,task,t,tariff):
        action=super().downgrade(s,task,t,tariff)
        if not (linked and anticipates):return action
        effect=self.disclosure.repeat_effect(s.id)
        # One comparable future order. Its expected operating margin is based on
        # the honest service at this listing, difficulty and settlement cap.
        vals=[]
        for model,cost,loss in [(s.claimed_model,s.honest_cost_per_1k,0),(s.actual_model,s.cost_per_1k,base.LOCK['penalty_expect'])]:
            a=base.LOCK['profiles'][model][str(task.difficulty)]
            revenue=sum(w*min(t['cap']/(1+tariff),s.price_per_1k*n/1000) for n,w in a['lengths'])
            margin=revenue-cost*a['tokens']/1000-loss
            if not vals:repeat=max(0,margin)
            value=margin+t['v']*a['q']*((self.bonus if self.contract=='C' else 0)+effect*repeat)
            vals.append(value)
        return vals[1]>vals[0]
def key(r):return r['seller_id'] if r['status']=='allowed' else None
def clean(r):return int(key(r)!=None and r['correct'] and r['attack_mode']=='none')
def experiment():
    global linked,anticipates
    base.market.QualityDisclosure=Routing;base.Book=Book
    results=[];comparisons=[]
    for seed in base.TEST:
        scenarios={}
        for anticipates in [False,True]:
            for linked in [False,True]:
                for contract in ['B','C']:
                    rows,b=base.run(seed,contract,.2,4,1,.05)
                    scenarios[anticipates,linked,contract]=rows
                    results.append(dict(seed=seed,forward=int(anticipates),route=int(linked),contract=contract,**base.metrics(rows,b)))
        for (f,l,c),rows in scenarios.items():
            for comparison,ref in [('routing',(f,False,c)),('bonus',(f,l,'B')),('future',(False,l,c))]:
                counts=Counter(same=0,switch=0,coverage=0)
                for x,y in zip(rows,scenarios[ref]):
                    assert x['task_id']==y['task_id']
                    a,b=key(x),key(y)
                    cat='coverage' if bool(a)!=bool(b) else 'switch' if a!=b else 'same'
                    counts[cat]+=clean(x)-clean(y)
                    counts['switch_count']+=bool(a and b and a!=b)
                    counts['action_changes']+=bool(a and a==b and x.get('target') and y.get('target') and x['downgrade']!=y['downgrade'])
                comparisons.append(dict(seed=seed,forward=int(f),route=int(l),contract=c,comparison=comparison,**counts))
    save('markets.csv',results);save('paired.csv',comparisons)
def evidence():
    schema=json.loads((base.OUT/'schema.json').read_text())
    out=[]
    for seed in base.TEST:
        groups={}
        with gzip.open(base.OUT/f'orders_{seed}.jsonl.gz','rt') as f:
            for line in f:
                r=dict(zip(schema,json.loads(line)));arm=r['arm']
                if not arm.startswith('E3_'):continue
                g=groups.setdefault(arm,Counter())
                if r['status']=='allowed':
                    ok=clean(r);g['clean']+=ok;g['cert']+=ok and r['receipt']!=None
                    g['paid']+=sum(r[x] for x in ['actual_cost','audit_cost','verification_fee','fixed_fee','earned'])
        for arm,g in groups.items():
            a=groups['E3_0.2_0.05']
            out.append(dict(seed=seed,arm=arm,clean=g['clean'],cert=g['cert'],paid=g['paid'],delta_clean=g['clean']-a['clean'],delta_cert=g['cert']-a['cert'],delta_paid=g['paid']-a['paid']))
    save('proof.csv',out)
if __name__=='__main__': evidence();experiment()
