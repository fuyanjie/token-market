"""Generate two aligned forest plots of the archived Dynamic minus Solo contrast."""
from pathlib import Path
from html import escape
import argparse
import csv

ROOT=Path(__file__).resolve().parents[1]


def figure(lang):
    def tr(z,e):
        return z if lang=='zh' else e
    with (ROOT/'data/wallet.csv').open(encoding='utf8',newline='') as f:
        records=list(csv.DictReader(f))
    rows={(r['measure'],float(r['scale'])):r for r in records}
    if len(records)!=6 or set(rows)!={(m,b) for m in ('UG','fee') for b in (.5,1.,2.)}:
        raise ValueError('Six unique paired effects are required.')
    for r in rows.values():
        if (int(r['n'])!=4400 or r['strategy']!='Dynamic' or r['ref']!='Solo' or r['env']!='4'
                or not float(r['lo'])<=float(r['estimate'])<=float(r['hi'])):
            raise ValueError('Unexpected archived market contrast.')
    ink='#133b40'
    textc='#496569'
    green='#006c5d'
    blue='#2b5d8b'
    title=tr('预算变化时，每 40 题多答对多少，每题少付多少？',
             'How do quality and spending change across wallet sizes?')
    desc=tr('Dynamic (Ours) 减去 Solo   ·   受监管的六席市场   ·   4,400 题   ·   24 次轮换   ·   均值与配对 95% 区间',
            'Dynamic (Ours) minus Solo   /   Six seats   /   4,400 tasks   /   24 rotations   /   Means and paired 95% intervals')
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="485" viewBox="0 0 1160 485" role="img">',
       f'<title>{escape(title)}</title><desc>{escape(desc)}</desc>',
       '<rect width="1160" height="485" rx="16" fill="#f5faf9"/>',
       '<g font-family="Arial, PingFang SC, Microsoft YaHei, sans-serif" font-variant-numeric="tabular-nums">']
    def text(x,y,s,size=17,c=textc,w=400,align='start'):
        a.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{w}" text-anchor="{align}">{escape(str(s))}</text>')
    def line(x,y,v,w,c='#d4e4e2',width=1):
        a.append(f'<path d="M{x} {y}L{v} {w}" stroke="{c}" stroke-width="{width}"/>')
    def fmt(number,sign=False):
        return (f'{number:+.2f}' if sign else f'{number:.2f}').replace('-','−')
    text(32,43,title,28,ink,700)
    text(32,77,desc,18)
    line(32,98,1128,98)
    text(34,134,tr('每席钱包','Per seat'),18,ink,600)
    text(34,163,tr('模拟微元','micro-CNY'),15)
    for j,b in enumerate([.5,1.,2.]):
        y=201+j*83
        text(34,y+5,tr(['半额','标准','双倍'],['Half','Standard','Double'])[j],18,ink,600)
        text(34,y+29,f'{int(b*15200):,}',18)
    for m,left,right,lo,hi,ticks,color,label in [
        ('UG',214,603,-.25,3.6,[0,1,2,3],green,
         tr('全链合格答对数差，每 40 题   ↑','Qualified answers per 40 tasks   ↑')),
        ('fee',704,1113,-36,5,[-30,-20,-10,0],blue,
         tr('每题实付差，模拟微元   ↓','Fee per task, simulated micro-CNY   ↓'))]:
        def x(v):return round(left+(right-left)*(v-lo)/(hi-lo),3)
        text((left+right)/2,134,label,19,ink,600,'middle')
        for tick in ticks:
            text(x(tick),164,str(tick).replace('-','−'),16,ink if tick==0 else textc,600 if tick==0 else 400,'middle')
            line(x(tick),173,x(tick),394,'#6b9392' if tick==0 else '#d8e6e3',2 if tick==0 else 1)
        for j,b in enumerate([.5,1.,2.]):
            v,lower,upper=[float(rows[m,b][k]) for k in ('estimate','lo','hi')]
            if not lo<=lower<=v<=upper<=hi:raise ValueError('Unexpected plotting range')
            y=201+83*j
            line(x(lower),y,x(upper),y,color,3)
            for u in (lower,upper):line(x(u),y-6,x(u),y+6,color,2)
            a.append(f'<circle cx="{x(v)}" cy="{y}" r="7" fill="{color}" stroke="#fff" stroke-width="1.5"/>')
            mid=(left+right)/2
            a.append(f'<rect x="{mid-126}" y="{y+12}" width="252" height="28" fill="#f5faf9"/>')
            text(mid,y+32,fmt(v,True)+'   ['+fmt(lower)+', '+fmt(upper)+']',18,color,600,'middle')
    line(32,422,1128,422)
    text(32,451,tr('半额钱包下，实付差的区间跨过零。标准与双倍钱包的配对均值和区间一致。',
                   'At half budget, the fee interval crosses zero. Standard and double budgets have identical paired estimates.'),17,ink,500)
    text(32,475,tr('标准钱包的联合检验校正后 p = 0.058，尚不足以同时确认提质和省费。',
                   'At standard budget, the adjusted joint test for quality and savings gives p = 0.058.'),16)
    return ''.join(a)+'</g></svg>\n'


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',required=True,type=Path)
    folder=p.parse_args().out
    folder.mkdir(parents=True,exist_ok=False)
    for code in ('zh','en'):
        (folder/f'wallet-{code}.svg').write_text(figure(code),encoding='utf8')
