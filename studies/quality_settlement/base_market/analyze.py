"""Verify paired orders, estimate market-level effects, and draw the price curve."""
import csv,gzip,json
from collections import defaultdict,Counter
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
P=Path(__file__).resolve().parent/"results"
arms=defaultdict(dict)
for r in csv.DictReader((P/"markets.csv").open()):
    arm=r.pop("arm");seed=int(r.pop("seed"))
    arms[arm][seed]={k:float(v) for k,v in r.items()}
ix=np.random.default_rng(20261202).integers(0,20,size=(10000,20))
def diff(a,b,k,scale):
    x=np.array([arms[a][s][k]-arms[b][s][k] for s in range(720,740)])/scale
    return [float(x.mean()),*map(float,np.percentile(x[ix].mean(axis=1),[2.5,97.5]))]
keys=json.loads((P/"schema.json").read_text())
switch=Counter(); anomalies=Counter();decomp=Counter(); target_seeds=[]
for s in range(720,740):
    traces=defaultdict(list)
    for line in gzip.open(P/f"orders_{s}.jsonl.gz",'rt'):
        r=dict(zip(keys,json.loads(line)));traces[r.pop("arm")].append(r)
    assert all(len(t)==480 for t in traces.values())
    for arm,rows in traces.items():
        assert [r["task_id"] for r in rows]==[r["task_id"] for r in traces["reference"]]
    for a,b,exclude in [('zero_B','zero_C',set()),('direct_matched','E2_C_4_0.2',{'path'})]:
        for r,t in zip(traces[a],traces[b]):
            assert all(r[k]==t[k] for k in r if k not in exclude),(a,b,r,t)
    for r,t in zip(traces['E1_B'],traces['E1_C']):
        assert (r["seller_id"],r["status"])==(t["seller_id"],t["status"])
        switch['eligible']+=bool(r['target'])
        switch['choices_changed']+=r['downgrade']!=t['downgrade']
        switch['wrong_to_right']+=bool(t['correct'])>bool(r['correct'])
        switch['right_to_wrong']+=bool(t['correct'])<bool(r['correct'])
    for r,t in zip(traces['E2_C_4_0.2'],traces['E2_B_4_0.2']):
        def clean(z):return int(bool(z['correct']) and z['attack_mode']=='none')
        label='both' if r['status']==t['status'] else ('only_C' if r['status']=='allowed' else 'only_B')
        decomp[label]+=clean(r)-clean(t)
        if r['earned']:
            anomalies['rewarded']+=1; anomalies[r['attack_mode']]+=1
            anomalies['total_paid']+=r['earned']
            if r['attack_mode']!='none': anomalies['bad_paid']+=r['earned']
effects={}
for a,b in [('E1_C','E1_B'),('E2_C_4_0.2','E2_B_4_0.2'),('E2_C_4_0.2','E2_C_0_0.2'),('E2_C_4_1','E2_C_4_0.2'),('A','E2_C_4_0.2'),('credit','E2_C_4_0.2'),('cap99','E2_C_4_0.2')]+[(f'E3_0.8_{f}','E3_0.2_0.05') for f in (.05,.1,.25,.5)]:
    effects[a+' vs '+b]={k:diff(a,b,k,4.8 if k in ('clean','correct','fill','unseen') else 1) for k in ('clean','correct','fill','cost','unseen')}
(P/'effects.json').write_text(json.dumps(dict(effects=effects,E1=switch,paid=anomalies,decomposition=decomp),indent=2))
pts=[effects[f'E3_0.8_{f} vs E3_0.2_0.05']['clean'] for f in (.05,.1,.25,.5)]
im=Image.new('RGB',(1050,610),'white');d=ImageDraw.Draw(im)
def font(size):return ImageFont.truetype('/System/Library/Fonts/STHeiti Light.ttc',size)
def label(x,y,s,size,**opts):d.text((x,y),s,font=font(size),fill='#203540',**opts)
label(50,26,'跨境验证覆盖率从 20% 提高到 80%',32)
label(50,81,'每百个请求的合格交付增量（配对均值及 95% 区间）',22)
xs=lambda x:150+(x-.05)*1770
ys=lambda y:170+(2-y)*32
for tick in (2,0,-2,-4,-6,-8,-10):
    y=ys(tick); d.line((125,y,978,y),fill='#8c9a9d' if tick==0 else '#e4ebed',width=2)
    label(77,y-12,str(tick),20)
xvals=(.05,.1,.25,.5)
d.line([(xs(x),ys(pt[0])) for x,pt in zip(xvals,pts)],fill='#27716e',width=4)
for x,(m,l,h) in zip(xvals,pts):
    x0=xs(x); d.line((x0,ys(l),x0,ys(h)),fill='#254f4e',width=3)
    for y in (l,h):d.line((x0-7,ys(y),x0+7,ys(y)),fill='#254f4e',width=3)
    d.ellipse((x0-6,ys(m)-6,x0+6,ys(m)+6),fill='#1b6863')
    label(x0,520,str(x),19,anchor="mt")
label(525,560,'增强验证每次收费（普通服务为 0.05 个平均基础账单）',21,anchor="mt")
im.save(P/'verification_price.png')
print(json.dumps(dict(E1=switch,paid=anomalies,decomp=decomp,CI={k:v['clean'] for k,v in effects.items()}),indent=1))
