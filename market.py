# 店铺报价、库存分配与订单结算
"""Token Market. Evaluator-only catalogue and pricing, CNY per million tokens."""
from decimal import Decimal as D
from pathlib import Path
import json
from collections import Counter

cfg = json.loads(Path(__file__).with_name("market.json").read_text(encoding="utf-8"))
rows = {(r[0],r[2]): dict(zip(cfg["fields"], r)) for r in cfg["rows"]}

def rates(key, step):
    r = rows[key]
    factor = D(40+step)/40
    return tuple(D(r[k])*factor for k in ("input","output"))

def bill(key, step, inputs=1024, outputs=128):
    if any(type(n)!=int or n<0 for n in (inputs,outputs)):
        raise ValueError("token counts")
    p,q = rates(key,step)
    return p*inputs+q*outputs  # micro CNY

def opening(key, rotation):
    s,m = key
    if m in cfg["variable"]:
        return rows[key]["opening_step"]
    ids = cfg["order"][m]
    j = (ids.index(s)-rotation)%len(ids)
    k = (len(ids)+1)//3
    return -2 if j<k else 2 if j>=len(ids)-k else 0

class Market:
    def __init__(self, rotation=0, dynamic=True):
        if rotation not in range(cfg["rotations"]):
            raise ValueError("rotation")
        self.z = {k:opening(k,rotation) for k in rows}
        self.dynamic = dynamic
        self.t = 0
        self.wave = 0
        self.used = Counter()
        self.events = {}

    def view(self):
        return [dict(shop=s,model=m,name=r["name"],price_in=str(p),price_out=str(q),
                     available=cfg["slots"]-self.used[s])
                for (s,m),r in rows.items() for p,q in [rates((s,m), self.z[s,m])]]

    def begin(self, t, wave=1):
        if not ((t==self.t+1 and wave==1 and t<=cfg["rounds"]) or
                (t==self.t and t>0 and self.wave==1 and wave==2)):
            raise ValueError("round / wave")
        if wave==1 and t>1 and (t-1)%cfg["period"]==0:
            if self.dynamic:
                self.update()
            self.events.clear()
        self.t,self.wave=t,wave
        self.used.clear()

    def mark(self,key,event):
        if not self.t or key not in rows or event not in ("H","E","A","freeze"):
            raise ValueError("event")
        self.events.setdefault((key,event),set()).add(self.t)

    def allocate(self,key,*,authorized,primary=True):
        if key not in rows or not self.t:
            raise ValueError("invalid order")
        if not authorized:
            return None
        if self.used[key[0]]>=cfg["slots"]:
            if primary:
                self.mark(key,"H")
            return None
        self.used[key[0]]+=1
        self.mark(key,"A")
        return (key,self.z[key])

    def update(self):
        nxt = self.z.copy()
        for k,z in self.z.items():
            h,e,a,f = [len(self.events.get((k,c),())) for c in ("H","E","A","freeze")]
            if f:
                continue
            if h>=2:
                nxt[k]=min(2,z+1)
            elif h==0 and e>=2 and not a and z>-2:
                floor = D(cfg["cost_factor"])*min(bill(j,0) for j in rows if j[1]==k[1])
                if bill(k,z-1)>=floor:
                    nxt[k]=z-1
        self.z=nxt

def contract(key, limit, deviate=False):
    """Private pre-execution decision. Use the resulting model and cap for actual delivery."""
    if type(limit)!=int or limit<=0:
        raise ValueError("output limit")
    r=rows[key]
    m=key[1]
    if deviate:
        if r["substitute"]!="—":
            return r["substitute"],limit,0
        if r["eligibility"]=="降低上限":
            return m,min(limit,cfg["cap"]),0
        if r["eligibility"]=="降限兼保底计费":
            return m,min(limit,cfg["cut"]),min(limit,cfg["floors"][(int(m[1:])-1)%3])
    return m,limit,0

def settle(ticket,limit,inputs,visible,deviate=False):
    key,z=ticket
    model,cap,floor=contract(key,limit,deviate)
    if type(visible)!=int or not 0<=visible<=cap:
        raise ValueError("incompatible delivery")
    billed=max(visible,floor)
    return dict(actual_model=model,cap=cap,cap_changed=cap<limit,visible=visible,
                billed=billed,extra=billed-visible,paid_micro=bill(key,z,inputs,billed))
