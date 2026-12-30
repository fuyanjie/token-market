"""Check aggregate means, contrasts and render the two buyer charts. No private inputs required."""
from pathlib import Path
import argparse,csv,statistics,math
root=Path(__file__).resolve().parents[1]/'data'
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,required=True)
out=parser.parse_args().out
out.mkdir(exist_ok=True,parents=True)
def read(k):return list(csv.DictReader(open(root/('buyer_order_'+k+'.csv'),encoding='utf-8')))
models=['Neural','Hybrid','Ensemble'];buyers=['Solo','Dynamic']
names=dict(Neural='纯神经网络',Hybrid='统计先验＋神经网络',Ensemble='历史集成')
schedules={'M':'领域静态 10','C':'纯链式 10','T':'链式 9＋静态 1'}
rows={(r['arch'],r['buyer'],r['metric'],r['panel']):r for r in read('means')}
assert len(rows)==222
tests={(r['model'],r['buyer'],r['metric'],r['contrast']):r for r in read('tests')}
def val(m,n,a,k='accuracy',p='id'):return float(rows[m,n,k,p][a])
def mem(m,n,a):return val(m,n,a,'item','memory')
def pct(m,n):return 100*(mem(m,n,'T')/mem(m,n,'M')-1)
def test(m,n,k='accuracy_id',c='T-M'):return tests[m,n,k,c]
def ci(r,s=1):
 return ('%+.3f [%+.3f, %+.3f]'%tuple(s*float(r[k]) for k in ('delta','low','high'))).replace('-','−')
def f(x):return f'{x:+.3f}'.replace('-','−')
for k,v in rows.items():
 rr=[r for r in read('seeds') if tuple(r[x]for x in ('arch','buyer','metric','panel'))==k]
 assert len(rr)==5
 for a in 'MCT':assert abs(statistics.mean(float(r[a])for r in rr)-float(v[a]))<1e-7
ink='#13363e';gray='#506679';green='#027765';orange='#ae551b';blue='#305ba6'
s=['<svg xmlns="http://www.w3.org/2000/svg" width="1520" height="874" viewBox="0 0 1520 874" style="font-family:Arial,PingFang SC,sans-serif"><rect width="1520" height="874" fill="white"/>']
def txt(x,y,t,size=21,c=ink,w=500,an='start'):
 s.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" text-anchor="{an}" fill="{c}">{t}</text>')
def line(x,y,u,v,c='#d7e4e7',width=1):
 s.append(f'<path stroke="{c}" stroke-width="{width}" d="M{x} {y} L{u} {v}"/>')
txt(42,58,'领域链式 9 遍＋静态 1 遍，与全程领域静态 10 遍相比',35,ink,700)
txt(1472,56,'Token Market   /   固定服务',21,gray,600,'end')
line(42,87,1476,87,ink,2)
txt(42,144,'买家与预测架构',25,ink,650)
txt(344,144,'记忆',28,ink,700);txt(429,142,'原题特异效应相对变化',21,gray)
txt(929,144,'泛化',28,ink,700);txt(1012,142,'同域正确率差 · 百分点',21,gray)
vals=[pct(m,n) for n in buyers for m in models]
a=max(5,math.ceil(max(map(abs,vals))/5)*5)
lim=max(.05,math.ceil(max(abs(float(test(m,n)[k])) for n in buyers for m in models for k in ('low','high'))*20)/20)
def X(v):return 761+395*v/a
def Y(v):return 1150+208*v/lim
for j in range(5):
 v=-a+a*j/4;u=lim*(j-2)/2
 for xx,k,lab in [(X,v,f'{v:g}%'),(Y,u,f'{u:g}')]:
  line(xx(k),182,xx(k),695,gray if not k else '#dfebed',1.6 if not k else 1)
  txt(xx(k),729,lab,17,gray,500,'middle')
for j,n in enumerate(buyers):
 txt(42,209+254*j,n,25,ink,700)
 for i,m in enumerate(models):
  c=[blue,green,orange][i];y=250+j*254+68*i
  txt(42,y+7,names[m],22,c,600)
  r=test(m,n);l,d,h=[float(r[k])for k in ['low','delta','high']]
  line(X(pct(m,n)),y,X(0),y,c,23)
  txt(884,y+7,f'{pct(m,n):+.2f}%',21,c,650,'end')
  line(Y(l),y,Y(h),y,c,3)
  for x in [Y(l),Y(h)]:line(x,y-7,x,y+7,c,2)
  s.append(f'<circle cx="{Y(d)}" cy="{y}" r="8" fill="{c}" stroke="white" stroke-width="2"/>')
  txt(1474,y+7,f(d),21,c,650,'end')
line(42,427,1474,427)
line(42,763,1474,763)
txt(42,804,'左图低于零表示原题依赖减弱。右图高于零表示新材料正确率提高，横线为单项 95% 配对区间。',21,gray)
txt(42,845,'3,200 个训练位置   ·   800 对替换干预，400 个共享块   ·   2,000 道同域题，500 个材料簇   ·   5 个配对种子',20,gray)
for (m,n,k,c),r in tests.items():
 metric,p=k.rsplit('_',1)
 assert abs(val(m,n,c[0],metric,p)-val(m,n,c[2],metric,p)-float(r['delta']))<1e-7
for r in read('interaction'):
 h,m=r['model'].split('-')
 assert abs(float(test(h,r['buyer'],r['metric'])['delta'])-float(test(m,r['buyer'],r['metric'])['delta'])-float(r['delta']))<1e-7
for n in buyers:
 for m in models:
  print(n,m,'item %',round(pct(m,n),2),'accuracy pp',ci(test(m,n)),'cost',ci(test(m,n,'cost_id')))
svg=''.join(s)+'</svg>'
(out/'buyer-order-zh.svg').write_text(svg,encoding='utf-8')
translations={'领域链式 9 遍＋静态 1 遍，与全程领域静态 10 遍相比': 'Nine chained passes and one mixed pass vs. ten mixed passes', '固定服务': 'Fixed service', '买家与预测架构': 'Buyer and architecture', '原题特异效应相对变化': 'Change in item effect', '同域正确率差 · 百分点': 'In-domain accuracy (pp)', '纯神经网络': 'Neural', '统计先验＋神经网络': 'Hybrid', '历史集成': 'Ensemble', '左图低于零表示原题依赖减弱。右图高于零表示新材料正确率提高，横线为单项 95% 配对区间。': 'Negative values indicate less item dependence on the left. Positive values indicate higher accuracy on the right. Lines show paired 95% intervals.', '3,200 个训练位置   ·   800 对替换干预，400 个共享块   ·   2,000 道同域题，500 个材料簇   ·   5 个配对种子': '3,200 training slots   ·   800 swaps in 400 shared blocks   ·   2,000 tasks in 500 material clusters   ·   5 paired seeds', '记忆': 'Memory', '泛化': 'Generalization', 'x="429"': 'x="477"', 'x="1012"': 'x="1144"', 'y="804" font-size="21"': 'y="804" font-size="19"'}
for a,b in translations.items():svg=svg.replace(a,b)
(out/'buyer-order-en.svg').write_text(svg,encoding='utf-8')
