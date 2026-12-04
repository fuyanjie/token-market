from pathlib import Path
import csv, statistics as st
D=Path(__file__).resolve().parent
rows=list(csv.DictReader((D.parent/'paired_results.csv').open()))
cal=[r for r in rows if r['split']=='calibration']
test=[r for r in rows if r['split']=='test']
u=st.mean(int(r['tokens3'])/1000 for r in cal)
base=st.mean(int(r['ok3']) for r in cal)
params={}; estimates=[]
for src in ['gsm8k','math500','pooled']:
    h=[]
    for group in ['gsm8k','math500']:
        h.extend((r,'37'[i%2]) for i,r in enumerate(r for r in rows if r['split']=='history' and r['source']==group))
    for m in '37':
        seen=[r for r in cal if src in ('pooled',r['source'])]+[r for r,j in h if j==m and src in ('pooled',r['source'])]
        params[src,m]=((1+sum(int(r['ok'+m]) for r in seen))/(len(seen)+2),st.mean(int(r['tokens'+m]) for r in seen)/1000)
    q3,t3=params[src,'3'];q7,t7=params[src,'7']
    threshold=.5*t3/(q7-q3)/u if q7>q3 else None
    estimates.append(dict(source=src,q3=q3,q7=q7,expected_tokens3=t3*1000,expected_tokens7=t7*1000,threshold_u=threshold))
out=[];ledger=[]
for c7 in [.75,1,1.5]:
 for info in ['source','pooled']:
  for mult in [0,.5,1,2,4]:
   for strategy in ['fixed','bonus','all7']:
    bonus=mult*u;k=wins=losses=ok=tokens=0;pay=cost=0
    for r in test:
        src=r['source'] if info=='source' else 'pooled'
        q3,t3=params[src,'3'];q7,t7=params[src,'7']
        lift=bonus*(q7-q3) if strategy=='bonus' else 0
        m='7' if strategy=='all7' or (strategy!='all7' and (1-c7)*t7+lift>.5*t3) else '3'
        right=int(r['ok'+m]); length=int(r['tokens'+m]); addon=bonus*(base if strategy=='fixed' else right if strategy=='bonus' else 0)
        ok+=right;k+=m=='7';wins+=m=='7' and right>int(r['ok3']);losses+=m=='7' and right<int(r['ok3']);tokens+=length;pay+=length/1000+addon;cost+=length/1000*(.5 if m=='3' else c7)
        if c7==1 and info=='source' and mult==1:ledger.append(dict(id=r['id'],policy=strategy,model=m,correct=right,payment=length/1000+addon))
    random_expected=sum(int(r['ok3']) for r in test)+k*sum(int(r['ok7'])-int(r['ok3']) for r in test)/len(test)
    out.append(dict(cost7=c7,info=info,bonus_u=mult,strategy=strategy,upgrades=k,rescued=wins,lost=losses,correct=ok,random_expected=random_expected,tokens=tokens,seller_receipts=pay,profit=pay-cost))
def save(name,data):
 with (D/name).open('w') as f:
    w=csv.DictWriter(f,data[0]);w.writeheader();w.writerows(data)
save('estimates.csv',estimates);save('results.csv',out);save('primary_orders.csv',ledger)
assert len(test)==96 and len(cal)==48
print(u,base,estimates)
for r in out:
 if r['cost7']==1 and r['info']=='source' and (r['bonus_u']==1 or r['strategy']=='bonus'):print(r)
