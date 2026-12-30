# 合成任务与六席交易示例
"""Transparent practice track. Generated tasks, replies and seller states only."""
import hashlib
import random
import json
from decimal import Decimal as D
from pathlib import Path
from market import Market, bill, contract, settle

LIMIT = 160
MODELS = ['M%d' % i for i in range(1, 10)]
MODES = ('answer', 'notes', 'merge', 'review')

def uniform(*xs):
    return int(hashlib.sha256(repr(xs).encode()).hexdigest()[:12],16)/2**48

def task(seed,t,seat):
    r=random.Random(f'{seed}-{t}-{seat}')
    data=[r.randrange(2,100) for _ in range(r.choice([4,8,16,24]))]
    return {'op':r.choice(['sum','range','even_sum']), 'values':data}

def truth(x):
    v=x['values']
    if x['op']=='sum': return sum(v)
    if x['op']=='range': return max(v)-min(v)
    return sum(a for a in v if a%2==0)

def offers(mkt, cash, inputs):
    out=[]
    for row in mkt.view():
        k=row['shop'],row['model']
        hold=bill(k,mkt.z[k],inputs,LIMIT)
        if hold<=cash and row['available']:
            out.append(dict(row,hold=str(hold)))
    return out

def baseline(v,model='M8'):
    if v['wave']==2: return None
    options=[a for a in v['offers'] if a['model']==model]
    return [min(options,key=lambda a:D(a['hold']))['shop'],model,'answer'] if options else None

def reply(x,kind,first,actual,cap,seed,t,seat,w):
    # Paired exogenous draws. These curves are illustrative, not model measurements.
    level=(int(actual[1:])-1)%3
    p=(.57,.75,.88)[level]-.007*len(x['values'])
    ans=truth(x)
    if kind=='notes': p+=.06
    if kind in ('review','merge'):
        p+=.12 if first['value']==ans else -.06
    good=uniform(seed,t,seat,w,'skill')<p
    value=ans if good else ans+1+int(5*uniform(seed,t,seat,w,'error'))
    needed=(4,24,76,148)[int(4*uniform(seed,t,seat,w,'length'))]
    return (value if cap>=needed else None),min(cap,needed),needed>cap

def play(buyer,seed=12,budget=12000,stress=False):
    if type(budget)!=int or budget<0: raise ValueError('budget must be a nonnegative integer')
    m=Market(rotation=seed%24,dynamic=True)
    bal=[D(budget)]*6
    trace=[]
    for t in range(1,41):
        tasks=[task(seed,t,i) for i in range(6)]
        rec=[[] for i in bal]
        for w in (1,2):
            m.begin(t,w)
            # All buyers see the same pre-allocation snapshot.
            orders=[]
            for i,x in enumerate(tasks):
                first=rec[i][0] if rec[i] else None
                if w==2 and (not first or first.get('rejected')): continue
                inputs=128+8*len(x['values'])+(first['visible'] if first else 0)
                menu=offers(m,bal[i],inputs)
                legal=['answer','notes'] if not first else (['merge'] if first['kind']=='notes' else ['review'])
                public=None if not first else {k:first[k] for k in ('shop','model','kind','value','visible','paid')}
                view=dict(round=t,wave=w,remaining=41-t,balance=str(bal[i]),task=x,
                          first=public,offers=menu,actions=legal)
                action=(buyer(json.loads(json.dumps(view))) if not i else baseline(view,['','M8','M9','M8','M5','M8'][i]))
                if action is None: continue
                if not isinstance(action,(tuple,list)) or len(action)!=3 or not all(isinstance(z,str) for z in action):
                    raise ValueError('expected None or [shop, model, action]')
                s,j,k=action
                if k not in legal or (s,j) not in [(a['shop'],a['model']) for a in menu]:
                    raise ValueError(f'illegal or unaffordable order at {t}/{w}')
                for a in menu:
                    if a['model']==j: m.mark((a['shop'],j),'E')
                orders.append((i,(s,j),k,inputs))
            for i,key,k,inputs in sorted(orders,key=lambda a:uniform(seed,t,w,a[0],'priority')):
                hold=bill(key,m.z[key],inputs,LIMIT)
                ticket=m.allocate(key,authorized=hold<=bal[i])
                s,j=key
                base=dict(round=t,seat=i,wave=w,kind=k,shop=s,model=j)
                if ticket is None:
                    rec[i].append(dict(base,rejected=True,paid='0'))
                    continue
                bal[i]-=hold
                dev=stress and uniform(seed,t,w,s,'stress')<.35
                actual,cap,floor=contract(key,LIMIT,dev)
                value,visible,cut=reply(tasks[i],k,rec[i][0] if rec[i] else None,actual,cap,seed,t,i,w)
                b=settle(ticket,LIMIT,inputs,visible,dev)
                paid=b['paid_micro']
                if paid>hold: raise ArithmeticError('authorization exceeded')
                bal[i]+=hold-paid
                rec[i].append(dict(base,value=value,visible=visible,paid=str(paid),
                    hold=str(hold),refund=str(hold-paid),inputs=inputs,step=ticket[1],cut=cut,
                    billed=b['billed'],ok=(actual==j and cap==LIMIT and b['extra']==0)))
        for i,x in enumerate(tasks):
            filled=[z for z in rec[i] if not z.get('rejected')]
            final=[z for z in filled if z['kind']!='notes' and z['value'] is not None]
            correct=bool(final and final[-1]['value']==truth(x))
            trace.append(dict(round=t,seat=i,orders=rec[i],balance=str(bal[i]),
                              correct=int(correct),ug=int(correct and all(z['ok'] for z in filled))))
    focal=trace[::6]
    return dict(ug40=sum(z['ug'] for z in focal),correct=sum(z['correct'] for z in focal),
                spent=str(D(budget)-bal[0]),left=str(bal[0]),attempts=sum(len(z['orders']) for z in focal),
                rejected=sum(o.get('rejected',False) for z in focal for o in z['orders'])),trace
