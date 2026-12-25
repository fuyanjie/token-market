"""Plot the 15 displayed fixed-service means on common axes. No interpolation."""
from html import escape
from pathlib import Path
import argparse
import csv
ROOT = Path(__file__).resolve().parents[1]

# Endpoints of short leaders for the recorded point cloud. All points come from the CSV.
LABELS = {
    'CAP':(155,544,'start'), 'Plan':(191,479,'end'), 'CLEAR':(280,511,'start'),
    'BEST-Route':(115,355,'start'), 'Direct':(347,434,'start'),
    'PILOT':(315,320,'end'), 'CARL':(393,387,'start'),
    'Dynamic':(394,165,'end'), 'Solo':(536,240,'start'),
    'MasRouter':(687,157,'start'), 'Cascade Routing':(934,156,'middle'),
    'UniScale':(886,385,'end'), 'Fixed':(905,326,'end'),
    'Select-Then-Decompose':(1093,285,'end'), 'Repeat':(882,529,'end'),
}


def figure(lang):
    def tr(z,e):
        return z if lang=='zh' else e
    with (ROOT/'data/fixed_service.csv').open(encoding='utf8',newline='') as f:
        data=sorted(csv.DictReader(f),key=lambda r:float(r['fee']))
    if len(data)!=15 or {r['method'] for r in data}!=set(LABELS):
        raise ValueError('Expected the complete fifteen-method release.')
    ink='#123b40'
    muted='#47636a'
    green='#006a58'
    line='#d6e6e1'
    gray='#506986'
    title=tr('哪种方法能用更少的钱答对更多题？','How much accuracy does each buyer get for its spending?')
    desc=tr('固定服务  ·  4,400 题  ·  五个配对种子  ·  每题均费和正确率均按全部到达题计算',
            'Fixed service   /   4,400 tasks   /   Five paired seeds   /   Means include all arrivals')
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="676" viewBox="0 0 1160 676" role="img">',
       f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
       '<rect width="1160" height="676" rx="16" fill="#f5faf9"/>',
       '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif" font-variant-numeric="tabular-nums">']
    def text(x,y,t,size=18,c=muted,w=400,align='start',outline=False):
        s=' stroke="#f5faf9" stroke-width="8" stroke-linejoin="round" paint-order="stroke"' if outline else ''
        a.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{w}" text-anchor="{align}"{s}>{escape(str(t))}</text>')
    def path(d,c=line,w=1,style=''):
        a.append(f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none" {style}/>')
    def x(t):return round(79+(t-90)*2.55,3)
    def y(t):return round(112+(58-t)*17.65,3)
    text(32,43,title,28,ink,700)
    text(32,77,desc,18)
    text(86,113,tr('正确率 %   ↑','Accuracy %   ↑'),17,ink,600)
    for off,label,c in [(737,tr('帕累托前沿','Pareto Frontier'),green),(928,tr('其余方法','Other methods'),gray)]:
        a.append(f'<circle cx="{off}" cy="107" r="6" fill="{c}"/>')
        text(off+15,113,label,17,c,600)
    for tick in range(35,56,5):
        path(f'M79 {y(tick)}H1116')
        text(63,y(tick)+6,tick,17,muted,400,'end')
    for tick in range(100,481,50):
        path(f'M{x(tick)} 133V562','#e3eeec')
        text(x(tick),589,tick,17,muted,400,'middle')
    path('M79 133V562H1116','#a6bfbd',1.6)
    text(599,621,tr('每题平均实付，模拟微元   →','Mean payment per task, simulated micro-CNY   →'),18,ink,600,'middle')
    points=[]
    for r in data:
        name=r['method']
        b=float(r['fee'])
        q=100*float(r['score'])
        ok=not any(float(v['fee'])<=b and float(v['score'])>=float(r['score']) and
                   (float(v['fee'])<b or float(v['score'])>float(r['score'])) for v in data)
        if ok!=bool(int(r['frontier'])) or not (90<=b<=490 and 33<=q<=56) or int(r['n'])!=4400:
            raise ValueError(name+' point or frontier outside the registered release')
        points.append((name,x(b),y(q),ok,f'{name} · {b:.2f} · {q:.2f}%'))
    # A horizontal segment means the same measured buyer remains eligible.
    staircase=''
    for name,u,v,ok,_ in points:
        if ok:staircase+=(f'H{u}V{v}' if staircase else f'M{u} {v}')
    path(staircase+'H1116','#8bbeb0',2,'stroke-dasharray="6 6"')
    for name,u,v,ok,tip in points:
        tx,ty,anchor=LABELS[name]
        ex=tx+{'start':-6,'middle':0,'end':6}[anchor]
        if name=='BEST-Route':ex=183
        if name=='Select-Then-Decompose':ex=1030
        path(f'M{u} {v}L{ex} {ty+(10 if ty<v else -7)}', '#6b9d90' if ok else '#96a8bb',1.6)
    for name,u,v,ok,tip in points:
        tx,ty,anchor=LABELS[name]
        c=green if ok else gray
        a.append(f'<g data-name="{escape(name)}"><title>{escape(tip.replace("Dynamic","Dynamic (Ours)"))}</title>')
        if name=='Dynamic':
            a.append(f'<polygon transform="translate({u} {v})" points="0,-15 3.88,-5.34 14.27,-4.64 6.28,2.04 8.82,12.14 0,6.6 -8.82,12.14 -6.28,2.04 -14.27,-4.64 -3.88,-5.34" fill="{c}" stroke="white" stroke-width="1.7" stroke-linejoin="round"/>')
        elif name=='Fixed':
            a.append(f'<circle cx="{u}" cy="{v}" r="8" stroke="{c}" stroke-width="2" fill="none"/>')
        else:
            rad=3.5 if name=='UniScale' else 5 if name=='CARL' else 7 if ok else 6
            a.append(f'<circle cx="{u}" cy="{v}" r="{rad}" fill="{c}" stroke="white" stroke-width="1.7"/>')
        text(tx,ty,'Dynamic (Ours)' if name=='Dynamic' else name,20 if ok else 18,c if ok else ink,700 if ok else 500,anchor,True)
        a.append('</g>')
    path('M32 638H1128','#c4dbd6')
    text(32,663,tr('虚线按均费上限筛选已测方法。CAP 的提交率为 56.91%。Fixed 和 UniScale 的均值接近，分别用空心圈和实心点表示。',
                      'Steps use observed fees only. CAP submitted on 56.91% of tasks. Fixed and UniScale nearly overlap (ring and dot).'),16)
    return ''.join(a)+'</g></svg>\n'


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    folder=p.parse_args().out
    folder.mkdir(parents=True,exist_ok=False)
    for code in ('zh','en'):
        (folder/f'cost-{code}.svg').write_text(figure(code),encoding='utf8')
