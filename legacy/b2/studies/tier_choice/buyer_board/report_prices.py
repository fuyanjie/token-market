"""Aggregate 20 paired markets against the 2x price reference."""
import csv,sys,statistics
from pathlib import Path
from collections import defaultdict
from decimal import Decimal

def report(d):
    groups=defaultdict(dict)
    for p in (10,11,14,16,20):
        for r in csv.DictReader(open(d/str(p)/'markets.csv')):
            assert int(r['requests'])==48 and float(r['spent'])<=dict(tight=31.5,wide=60)[r['budget']]
            groups[r['rule'],r['budget'],r['feedback'],p][r['seed']]=r
    assert len(groups)==100
    names=dict(price='最低总价',fixed='固定店铺',quality='历史质量',reputation='质量＋履约声誉',paced='余额规划',
               tight='紧',wide='宽',timely='及时',sparse='稀疏')
    rows=[]
    for (rule,b,f,p),g in sorted(groups.items()):
        ref=groups[rule,b,f,20]
        assert len(g)==20 and g.keys()==ref.keys()
        def total(k):return sum(int(r[k]) for r in g.values())
        delta=[int(r['good'])-int(ref[s]['good']) for s,r in g.items()]
        gain=sum(delta)/9.6
        w=2.093*statistics.stdev(delta)/20**.5*100/48
        rows.append([names[rule],names[b],names[f],p/10,total('filled'),total('seven'),
                     sum(Decimal(r['spent']) for r in g.values()),total('breach'),total('good'),
                     *[round(v,3) for v in (total('good')/9.6,gain,gain-w,gain+w)]])
    header='策略 预算 反馈 7B价比 成交 7B成交 总支出 违约 合格 每百任务合格 相对2倍净增 区间下限 区间上限'.split()
    with open(d/'results.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
    html='''<!doctype html><html lang="zh"><meta charset="utf-8"><title>任务 1 · 型号价格对照</title>
<style>body{font:16px/1.6 system-ui;padding:2vw;color:#172c45}table{border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:7px 10px;text-align:right;white-space:nowrap}th{position:sticky;top:0;background:#193a55;color:white}tr:nth-child(even){background:#eef5fa}select{padding:6px;font-size:16px}</style>
<h1>任务 1 · 7B 同档基价对照</h1><p>每行 20 场、960 个原始任务。成交、支出（积分）、违约及合格均为累计值。合格要求答对且足档。紧、宽预算每场分别为 31.5、60 积分。<br>净增与 95% 配对区间按每百任务计算，相对同策略、同条件的 2 倍价。区间仅反映固定题集上的市场波动。</p>
<label>策略 <select onchange="for(const r of document.querySelectorAll('tbody tr'))r.hidden=this.value!='全部'&&r.cells[0].textContent!=this.value"><option>全部</option>'''
    html+=''.join('<option>'+n+'</option>' for n in sorted({r[0] for r in rows}))+'</select></label><p></p><table><thead><tr>'
    html+=''.join('<th>'+x+'</th>' for x in header)+'</tr></thead><tbody>'
    for row in rows:html+='<tr>'+''.join('<td>'+str(v)+'</td>' for v in row)+'</tr>'
    (d/'results.html').write_text(html+'</tbody></table></html>')

if __name__=='__main__':report(Path(sys.argv[1])/'price_sweep')
