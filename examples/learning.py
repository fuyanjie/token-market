"""Regenerate the two eight-pass figures and their source table from cached paired fits."""
from pathlib import Path
import argparse, csv
import numpy as np

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--out', required=True, type=Path)
dest = p.parse_args().out
dest.mkdir(parents=True, exist_ok=False)
with np.load(root/'open/paired.npz', allow_pickle=False) as d:
    loss, acc = d['loss'].astype(float), d['accuracy'].astype(float)
assert loss.shape == (5,800,4,3,5) and acc.shape == (5,800,4,3)
assert np.isfinite(loss).all() and ((acc>=0)&(acc<=1)).all()
change = loss[:,:,:,0] - loss[:,:,:,1]
item = (change[:,:,:,0]-change[:,:,:,1]).mean(1)
quality = acc[:,:,:,1].mean(1)*100
delta = quality-quality[:,0:1]
names = ['Balanced mix','Grouped long blocks','Dispersed short blocks','Mixed tail']
with (dest/'learning.csv').open('w',newline='',encoding='utf8') as f:
    w=csv.writer(f)
    w.writerow(['schedule','seed_index','item_effect_mse','new_material_accuracy_pct_IN','vs_mix_pp_IN'])
    for k,name in enumerate(names):
        for i in range(5):
            w.writerow([name,i+1,item[i,k],quality[i,k],delta[i,k]])
        w.writerow([name,'mean',item[:,k].mean(),quality[:,k].mean(),delta[:,k].mean()])
# Both panels use the same static reference. Keep the published CSV in native units.
with (dest/'learning.csv').open(encoding='utf8',newline='') as f:
    rows={(r['schedule'],r['seed_index']):r for r in csv.DictReader(f)}
def effect(k,seed,left_panel):
    r=rows[names[k],seed]
    if not left_panel:return float(r['vs_mix_pp_IN'])
    base=float(rows[names[0],seed]['item_effect_mse'])
    return 100*(float(r['item_effect_mse'])/base-1)
for lang in ['zh','en']:
    def tr(z,e): return z if lang=='zh' else e
    ink='#153b42'
    teal='#006e69'
    red='#ad4827'
    dim='#45646b'
    title=tr('链式训练与静态混合如何影响记忆和泛化？','Memory and generalization under chained training and static mixing')
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="506" viewBox="0 0 1140 506" role="img"><title>{title}</title><rect width="1140" height="506" fill="#f7faf9" rx="16"/><g font-family="Arial, PingFang SC, sans-serif" fill="{ink}">']
    def text(x,y,t,size=17,color=ink,weight=400,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{t}</text>')
    def line(x,y,X,Y,c,w=1):
        svg.append(f'<path d="M{x},{y} L{X},{Y}" stroke="{c}" stroke-width="{w}"/>')
    def dot(x,y,c):
        svg.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="white" stroke="{c}" stroke-width="2"/>')
    text(32,43,title,28,ink,700)
    text(32,77,tr('两图均以静态混合为零基线  ·  同一批训练题  ·  每题出现 8 次  ·  640 步更新  ·  5 个配对种子','Both panels use static mixing as zero   /   Same tasks   /   8 exposures per task   /   640 updates   /   5 paired seeds'),18,dim)
    line(32,100,1108,100,'#c5d8d7')
    text(32,143,tr('训练方式','Schedule'),18,dim,600)
    text(370,143,tr('记忆','Memorization'),23,teal,700,'middle')
    text(825,143,tr('泛化','Generalization'),23,red,700,'middle')
    def left(v):return 225+(v+45)/54*290
    def right(v):return 680+(v+1.25)/1.5*290
    for fun,vals in [(left,[-40,-30,-20,-10,0,8]),(right,[-1.2,-.8,-.4,0,.2])]:
        for v in vals:
            x=fun(v)
            line(x,166,x,410,'#53777b' if v==0 else '#d7e4e2',2 if v==0 else 1)
            text(x,435,f'{v:g}',15,dim,400,'middle')
    for k,name in enumerate(tr(['静态混合','按操作链式','分散短块','按领域链式'],['Static mixing','Operation chain','Dispersed short blocks','Domain chain'])):
        y=193+k*63
        text(32,y+6,name,18,ink,600 if k==0 else 400)
        for fun,c,xnum in [(left,teal,623),(right,red,1108)]:
            arr=[effect(k,str(j),fun==left) for j in range(1,6)]
            estimate=effect(k,'mean',fun==left)
            if k:
                for i,v in enumerate(arr): dot(fun(v),y+[-14,10,-7,16,5][i],c)
            x=fun(estimate)
            svg.append(f'<path d="M{x} {y-8}l8 8 -8 8 -8 -8Z" fill="{c}"/>')
            number=(f'{estimate:+.2f}' if k else '0.00')+('%' if fun==left else tr(' 个百分点',' pp'))
            text(xnum,y+6,number,16,c,700,'end')
    text(32,481,tr('○ 单种子配对变化    ◆ 五种子均值对比     左图为原题特异效应的相对变化，右图为 2,000 道新材料题的正确率差。','○ Paired seed     ◆ Comparison of means      Left: relative change in item effect. Right: accuracy gap on 2,000 new tasks.'),17,dim)
    (dest/f'learning-{lang}.svg').write_text(''.join(svg)+'</g></svg>',encoding='utf8')
