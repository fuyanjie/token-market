# 离线交互报告生成器
"""Offline, dependency-free summary built from approved aggregate tables."""
import json
from evidence import portfolio, read

def render(board,tests):
    samples={a:portfolio({a:1}) for a in ('D9','G88')}
    totals=read('fixed_panels')
    panels=[]
    for name in dict.fromkeys(r['method'] for r in totals):
        def panel_accuracy(label):
            sub=[r for r in totals if r['method']==name and r['panel']==label]
            return sum(int(r['correct']) for r in sub)/sum(int(r['n']) for r in sub)
        panels.append([name]+[panel_accuracy(k) for k in ('tn','ts','to','weak_clean')])
    econ=[dict(r,method={'Econ90':'Dynamic','Core.Econ90':'first'}.get(r['method'],r['method'])) for r in read('economy')]
    values = {(r['arch'], r['buyer'], r['metric'], r['panel']):r
              for r in read('buyer_order_means')}
    settings = []
    for buyer in ('Solo','Dynamic'):
        for arch in ('Neural','Hybrid','Ensemble'):
            for schedule in ('M','C','T'):
                row = [buyer,arch,schedule]
                for measure,panel in [('item','memory'),('accuracy','id'),('cost','id')]:
                    row.append(float(values[arch,buyer,measure,panel][schedule]))
                settings.append(row)
    payload=json.dumps([board,panels,samples,read('wallet'),econ,
                        [r for r in read('learning') if r['seed_index']=='mean'],settings],ensure_ascii=True,allow_nan=False)
    return PAGE.replace('@DATA@',payload)

PAGE="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,"><title>Token Market · Results / 交互报告</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f4ef;color:#142e32;font:16px/1.6 system-ui,sans-serif}
main,header>div{max-width:1020px;margin:auto;padding:25px}header{background:#11383a;color:white}
h1{font-size:clamp(33px,6vw,60px);letter-spacing:-.045em;margin:20px 0 0;line-height:1.1}
h2{font-size:24px;margin:0 0 10px;line-height:1.35}p{max-width:78ch;margin:12px 0}
small,b,button{font:600 13px/1.6 ui-monospace,monospace;letter-spacing:.03em}header small{color:#9bedce}
button{float:right;border:1px solid #9bedce;border-radius:20px;color:white;background:none;padding:4px 13px;cursor:pointer}
section{padding:24px;margin-bottom:20px;background:#fff;border-radius:16px;border:1px solid #dfe4de}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 6px}
strong{display:block;font-size:clamp(21px,4vw,38px);letter-spacing:-.03em;color:#08785d}
table{width:100%;font-size:15px;font-variant-numeric:tabular-nums;border-collapse:collapse}
th,td{text-align:right;padding:8px;border-bottom:1px solid #e6eae6;white-space:nowrap}
td:first-child,th:first-child{text-align:left}th{color:#526769;font-size:13px}
tr.key{background:#def5ea}tr.ref{background:#f7f0da}.scroll{overflow:auto}
input{width:100%;accent-color:#08785d}b{color:#08785d}footer{font-size:14px;color:#536362}
@media(max-width:600px){main,header>div,section{padding:14px}.grid{grid-template-columns:1fr}strong{display:inline;margin-right:10px}body{font-size:15px}h2{font-size:20px}}
td strong{display:inline;font-size:inherit;color:inherit;font-weight:800}ins{text-decoration:underline;text-underline-offset:3px}tr.key,tr.ref{background:white} 
html{scroll-padding-top:14px}button:hover{background:#195952}
#frontier{border-top:4px solid #08785d}
#frontier output,#share{color:#08785d;font-weight:750;font-variant-numeric:tabular-nums}
input[type=range]{height:26px;margin:8px 0;cursor:pointer}
#choice{padding:14px 16px;margin:4px 0 14px;background:#eaf6ef;border-radius:8px;line-height:1.5}
#choice strong{display:inline;font-size:20px;letter-spacing:normal}
#efficient tr.active{background:#e1f4e9;font-weight:650}
#efficient tr.over{color:#647574}
label{font-weight:600}#frontier h3{font-size:18px;margin:24px 0 4px}
#frontier p,.note{font-size:15px;color:#415d5f}input{display:block}
header small{display:inline-block;font-size:12px}
th{white-space:normal}td:first-child{min-width:96px;white-space:normal}
.grid>div{min-width:0}.scroll{max-width:100%}
@media(max-width:600px){header small{font-size:10px}.scroll table{font-size:14px;min-width:460px}.scroll th{font-size:12px}#frontier table{min-width:0}#frontier td,#frontier th{padding:7px 5px}#frontier td:first-child{min-width:0}#choice{padding:11px 12px}#choice br{display:block}#choice{font-size:14px}.scroll:has(th:nth-child(4))::before{display:block;text-align:right;color:#426662;font-size:12px;content:'Scroll for more ↔'}html:lang(zh) .scroll:has(th:nth-child(4))::before{content:'左右滑动查看完整表格 ↔'}#choice strong{font-size:17px}}
@media print{body{background:white}button,input{display:none}section{break-inside:avoid;padding:10px}.scroll{overflow:visible}th,td{white-space:normal}}
#frontier .full{display:flex;gap:9px;align-items:center;font-weight:500;font-size:15px;margin:10px 0 18px}
#frontier input[type=checkbox]{display:inline-block;width:18px;height:18px;margin:0}
#one th{vertical-align:bottom}#one tr.key,#core tr.key{background:#eaf7ef}
#one td:first-child{min-width:180px}
#one details{border-top:1px solid #dce7e4;padding-top:16px;margin-top:20px}
#one summary{color:#10634e;font-weight:650;cursor:pointer}
a{color:#006455}#one strong,#one ins{text-decoration-color:#08785d}
.grid>div{padding:10px 12px;border-left:3px solid #d7ebe6}
#one .scroll,#three .scroll{border-radius:7px}
@media(max-width:600px){#one td:first-child{min-width:135px;max-width:145px}
#one .scroll :is(td,th):first-child{position:sticky;left:0;background:#fff;border-right:1px solid #dfebe7}
#one .scroll .key td:first-child{background:#eaf7ef}
#one .scroll table{min-width:565px}
#efficient .scroll table{font-size:13px}
#efficient .scroll td,#efficient .scroll th{font-size:12px}
#frontier .full{font-size:14px}
#efficient .scroll::before{display:none!important}
}
@media(max-width:620px){
 #order .scroll::before{display:none!important}
 #order .scroll table{min-width:0;width:100%;table-layout:fixed;font-size:clamp(11px,3.3vw,14px)}
 #order .scroll :is(th,td){min-width:0;white-space:normal;line-height:1.4;padding:10px 2px;overflow-wrap:normal}
 #order .scroll tbody td:not(:first-child){white-space:nowrap;font-variant-numeric:tabular-nums}
 #order .scroll :is(th,td):first-child{width:29%;text-align:left}
 #order .scroll :is(th,td):nth-child(2){width:26%}
 #order .scroll :is(th,td):nth-child(3){width:25%}
 #order .scroll th{font-size:clamp(10px,3vw,13px)}
}
#order select{font:inherit;border:1px solid #518279;border-radius:6px;color:#123a36;background:white;padding:5px 8px;max-width:100%}
#order label{display:inline-block;padding:8px 15px 6px 0}
#order-note{border-left:3px solid #1e765d;background:#eff8f2;padding:10px 14px}
#order-table .scroll{margin-top:12px}#order-table tr.key{background:#eaf7ef}
#order p,#mind p{font-size:15px;color:#415d5f}
header small{max-width:66%;line-height:1.4}header button{font-size:14px}
@media(max-width:480px){#order label{display:block;padding-bottom:0}#order label span{display:inline-block;min-width:92px}#order select{font-size:15px}#start pre{font-size:12px}td{overflow-wrap:anywhere}#choice strong{overflow-wrap:anywhere}}
</style>
<header><div><button id="lang">中文</button><small>OFFLINE BUYER BENCHMARK</small>
<h1>Token Market</h1><p id="intro"></p></div></header>
<main><section id="start"></section><section id="one"></section>
<section id="frontier"><div id="scope"></div>
<label class="full"><input type="checkbox" id="full"><span id="full-name"></span></label>
<label for="limit" id="fee-label"></label> <output id="value" for="limit"></output>
<input id="limit" type="range" min="0" max="500" step="1" value="250">
<div id="choice" aria-live="polite"></div><div id="efficient"></div><div id="core"></div></section>
<section><div id="two"></div><label for="mix" id="lbl"></label> <output id="share"></output>
<input type="range" id="mix" min="0" max="100" value="25"><div id="numbers" aria-live="polite"></div></section>
<section id="three"></section><section id="audit"></section><section id="order"></section><section id="mind"></section><footer id="foot"></footer></main>
<script>
const [board,panels,sets,market,economy,learning,settings]=@DATA@;
const language=new URLSearchParams(location.search).get('lang') || location.hash.slice(1);
let zh=language==='zh'||(language!=='en'&&navigator.language.startsWith('zh'));
const el=id=>document.getElementById(id),L=(a,b)=>zh?b:a,
pct=x=>(100*x).toFixed(2)+'%',signed=x=>(x>0?'+':'')+x.toFixed(2),
grid=arr=>'<div class="grid">'+arr.map(([x,y])=>'<div><strong>'+x+'</strong>'+y+'</div>').join('')+'</div>';
const coverage=x=>x<1&&100*x>=99.995?(100*x).toFixed(3)+'%':pct(x);
const displayName=t=>t==='Dynamic'?'Dynamic (Ours)':t;
function table(cols,rows,mode=''){
 function mark(t,row,j){
   if(j===0)return displayName(t);let values,sign=-1;
   if(mode==='methods'&&j>=1){
     values=rows.map(r=>r[j]);sign=[2,3].includes(j)?1:-1;
   }else if(mode==='mix'&&j>=2&&j<=4){
     values=row.slice(2,5);
   }else return t;
   const k=[...new Set(values.map(parseFloat))].sort((a,b)=>sign*(a-b)).indexOf(parseFloat(t));
   return k===0?'<strong>'+t+'</strong>':k===1?'<ins>'+t+'</ins>':t;
 }
 return '<div class="scroll" tabindex="0"><table><thead><tr>'+cols.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
 rows.map(r=>'<tr class="'+(r[0]=='Dynamic'?'key':r[0]=='Solo'?'ref':'')+'">'+r.map((t,j)=>'<td>'+mark(t,r,j)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
// Report measured means only. This control never changes the underlying contracts.
function filterMean(){
 const all=el('full').checked?board.filter(r=>r.done===1):board;
 const front=all.filter(x=>!all.some(y=>y.fee<=x.fee&&y.score>=x.score&&(y.fee<x.fee||y.score>x.score))).sort((a,b)=>a.fee-b.fee);
 const fee=Number(el('limit').value), eligible=front.filter(r=>r.fee<=fee);
 const pick=eligible[eligible.length-1];
 el('value').textContent=fee+L(' simulated micro-CNY',' 模拟微元');
 el('choice').innerHTML=pick ?
    L('Highest observed accuracy at this mean spending limit','此均费内正确率最高的方法')+'<br><strong>'+displayName(pick.method)+'</strong><br>'+
    pct(pick.score)+L(' correct · fee ',' 正确率 · 均费 ')+pick.fee.toFixed(2)+L(' · submitted ',' · 提交率 ')+coverage(pick.done)
    :L('No method meets this limit. Minimum mean fee is ','没有符合条件的方法。最低均费为 ')+front[0].fee.toFixed(2)+L('.','。');
 el('efficient').innerHTML=table([L('Pareto Frontier','帕累托前沿'),L('Fee','均费'),L('Accuracy','正确率'),L('Submitted','提交率')],front.map(r=>[r.method,r.fee.toFixed(2),pct(r.score),coverage(r.done)]));
 el('efficient').querySelectorAll('tbody tr').forEach((tr,i)=>{
  tr.className=front[i]===pick?'active':front[i].fee>fee?'over':'';
  if(front[i]===pick)tr.setAttribute('aria-current','true');
 });
}
function drawFrontier(){
 el('scope').innerHTML='<b>01a / PARETO FRONTIER</b><h2>'+L('Which buyer fits a mean spending target?','按每题平均支出，能选哪种策略？')+'</h2><p>'+
   L('Six of 15 methods lie on the observed cost–accuracy Pareto frontier. The slider filters recorded means across all 4,400 tasks. A separate checkbox recomputes the frontier among buyers with 100% submission. The original cash cap stays at 1,000 per task.',
   '15 种方法中，6 种处在均费与正确率的帕累托前沿。滑块筛选 4,400 题的观测均值。勾选下方选项后，只用每题均有提交的方法重算前沿。原实验的每题现金上限仍为 1,000 模拟微元。')+'</p>';
 el('full-name').textContent=L('Require a submitted answer on every task and seed','只看每题、每种子都有提交的方法');
 el('fee-label').textContent=L('Max. mean fee','平均费用上限');
 filterMean();
 const v=economy.find(r=>r.method==='first'),u=economy.find(r=>r.method==='Dynamic');
 el('core').innerHTML='<h3>'+L('Where does Dynamic save?', 'Dynamic 的节省来自哪一步？')+'</h3>'+
   table([L('Same 4,400 tasks','同一批 4,400 题'),L('Mean fee','每题实付'),L('Accuracy','正确率')],economy.map(r=>[r.method==='first'?L('Low-cost single order','低价首单对照'):r.method,(+r.fee).toFixed(2),pct(+r.score)]))+
   '<p>'+L('Against the low-cost single-order control, allowing multiple orders changes accuracy by ','与低价首单对照相比，允许多单后正确率变化为 ')+
   signed((u.score-v.score)*100)+L(' pp and spending by ',' 个百分点，每题实付变化为 ')+signed(u.fee-v.fee)+
   L(' micro-CNY. The single-order control spends less than Solo. Opening more routes also changes first purchases. The middle row is a diagnostic outside the frontier.',' 模拟微元。低价单笔对照比 Solo 少付。开放多单也可能改变首单。中间一行只用于解释费用，不参与前沿比较。')+'</p>';
}
function mix(){
 const w=el('mix').value/100;
 el('share').textContent=Math.round(w*100)+'%';
 el('numbers').innerHTML=table([L('Panel','分区'),'N',L('Direct','直答'),L('Fixed','固定分工'),L('Mix','组合'),L('Mean fee','均费')],
 sets.D9.slice(1).map((r,i)=>{let g=sets.G88[i+1];return [L(['New material','Held source','New combination','Overall'][i],['新材料','留来源','新组合','合计'][i]),r.n,pct(r.accuracy),pct(g.accuracy),pct((1-w)*r.accuracy+w*g.accuracy),((1-w)*r.fee+w*g.fee).toFixed(2)]}),'mix');
}
function drawOrder(){
 const currentBuyer=el('buyer-select')?.value||'Dynamic';
 const currentArch=el('arch-select')?.value||'Hybrid';
 const picker=(label,id,items)=>'<label><span>'+label+' </span><select id="'+id+'">'+items.map(t=>'<option>'+t+'</option>').join('')+'</select></label>';
 el('order').innerHTML='<b>05 / TEN PASSES</b><h2>'+L('Buyer memory and transfer by training schedule','三种训练日程下，买家记住了什么？')+'</h2><p>'+
 L('Choose a buyer and an architecture to compare three schedules. Each uses 3,200 training positions and 800 updates. Accuracy and cost refer to 2,000 new-material tasks.',
 '选定同一买家和架构，比较三种领域训练日程。每组 3,200 个训练位置、800 步更新。正确率和均费取自 2,000 道同域新材料题。')+'</p>'+
 picker(L('Buyer','买家'),'buyer-select',['Solo','Dynamic'])+picker(L('Architecture','架构'),'arch-select',['Neural','Hybrid','Ensemble'])+
 '<div id="order-table"></div><p id="order-note" aria-live="polite"></p><p>'+
 L('The table uses archived five-seed means. Item dependence subtracts the same-material probe from the original-item effect. The 800 pairs share 400 material blocks. Compare within an architecture. These descriptive differences do not identify a causal pathway.',
 '表中是五个种子的归档均值。原题依赖为原题效应减去同材料异问效应，800 对干预共享 400 个材料块。请在同一架构内比较。均值差不能说明依赖下降导致了泛化改善。')+'</p>';
 el('buyer-select').value=currentBuyer;el('arch-select').value=currentArch;
 const refresh=()=>{
  const pick=settings.filter(r=>r[0]===el('buyer-select').value&&r[1]===el('arch-select').value);
  const titles=L(['Static mix × 10','Domain chain × 10','Chain 9 + mix 1'],['领域静态 10','领域链式 10','链式 9＋静态 1']);
  el('order-table').innerHTML=table([L('Training','训练日程'),L('Item effect ↓','原题依赖 ↓'),L('Accuracy ↑','正确率 ↑'),L('Fee ↓','均费 ↓')],pick.map((r,i)=>[titles[i],r[3].toFixed(6),r[4].toFixed(3)+'%',r[5].toFixed(2)]));
  el('order-table').querySelector('tbody tr:last-child').classList.add('key');
  const [a,,b]=pick,delta=b[4]-a[4];
  el('order-note').textContent=L('Chain 9 + mix 1 vs. static 10 · item effect ','链式 9＋静态 1 相对静态 10 · 原题依赖 ')+
       signed(100*(b[3]/a[3]-1))+L('% · accuracy ','% · 正确率 ')+(delta>0?'+':'')+delta.toFixed(3)+L(' pp · fee ',' 个百分点 · 每题实付 ')+signed(b[5]-a[5])+L(' micro-CNY',' 模拟微元');
 };
 el('buyer-select').onchange=refresh;el('arch-select').onchange=refresh;refresh();
}
function draw(){
 drawOrder();
 drawFrontier();
 el('start').innerHTML='<b>00 / RUN YOUR BUYER</b><h2>'+L('Evaluate a buyer on recorded tasks','用真实推理缓存评测自己的买家')+'</h2>'+grid([['8,000',L('training tasks','训练题')],['4,400',L('open evaluation tasks','开放复验题')],['30',L('available workflows','可选采购合同')]])+'<p>'+L('Copy examples/real_buyer.py to the parent directory as buyer.py. Choose from public task features. A paid receipt unlocks the follow-up decision.','把 examples/real_buyer.py 复制到上级目录并改名 buyer.py。先依据买前特征选合同，再按付费回执决定是否追加。')+'</p><pre style="overflow:auto;padding:14px;background:#11383a;color:#a2fadb">python3 -I -B tm.py real --buyer ../buyer.py --out ../mine</pre><p>'+L('Example buyer · 2,018 correct / 4,400 · 7,016 calls · 329.40 micro-CNY per task. Offline feature-based evaluation. No raw texts or hidden leaderboard.','示例买家答对 2,018 / 4,400 题，调用 7,016 次，平均每题 329.40 模拟微元。离线特征评测，不含原始文本或盲测榜单。')+'</p>';
 el('audit').innerHTML='<b>04 / EXTERNAL VALIDITY</b><h2>'+L('Where the market differs from observed supply','模拟市场与外部观测的差异')+'</h2>'+table([L('Model','型号'),L('TM shops','模拟店数'),L('Providers','提供商数'),L('TM out/in','模拟出入价比'),L('Observed','观测出入价比')],[['Qwen3-32B',16,3,'4.00','3.50'],['Qwen3.5-9B',18,5,'7.30','1.50'],['Qwen3.5-27B',20,4,'8.00','9.18']])+'<p>'+L('OpenRouter snapshot · 2026-12-24 · three matched models. Median output length is 2 tokens in 39,600 Token Market direct calls versus 136 in 10,000 Azure conversation requests. Different workloads limit extrapolation.','OpenRouter 2026-12-24 快照匹配三款。39,600 次 Token Market 直答输出中位数为 2 个 token，Azure 的 10,000 次对话请求为 136 个。任务构成不同，结论不能直接外推。')+'</p>';
 const material={'Balanced mix':'0.00072','Grouped long blocks':'0.00029','Dispersed short blocks':'0.00065','Mixed tail':'0.00079'};
 const names={'Balanced mix':'静态混合','Grouped long blocks':'操作链式 7＋混合 1','Dispersed short blocks':'分散短块 7＋混合 1','Mixed tail':'领域链式 7＋混合 1'};
 el('mind').innerHTML='<b>06 / EIGHT PASSES</b><h2>'+L('Separate controller experiment · eight passes','独立控制器对照 · 八遍训练')+'</h2>'+
   table([L('Schedule','日程'),L('Item effect','原题特异效应'),L('Material effect','材料特异效应'),L('New material','新材料正确率'),L('vs. mix (pp)','相比混合（百分点）')],
    learning.map(r=>[L(({'Balanced mix':'Static mixing','Grouped long blocks':'Operation chain 7 + mix 1','Mixed tail':'Domain chain 7 + mix 1','Dispersed short blocks':'Short blocks 7 + mix 1'})[r.schedule]||r.schedule,names[r.schedule]),(+r.item_effect_mse).toFixed(5),material[r.schedule],(+r.new_material_accuracy_pct_IN).toFixed(2)+'%',signed(+r.vs_mix_pp_IN)]))+
   '<p>'+L('Static mixing covers all eight domains in every batch. Operation chains group similar tasks for seven passes, then mix for one. 800 replacement pairs in 400 groups and five seeds. Item and material effects are differences in prediction MSE. New-material accuracy uses 2,000 tasks in the IN arm. Relative to static mixing, operation chains show a 38% smaller item effect and accuracy only 0.16 percentage points lower. In a supplementary comparison with short blocks, operation chains show a 16% smaller effect and 0.22 points higher accuracy, with gains across all five seeds. Similar means do not establish equivalence. This is a separate controller experiment.',
   '静态混合每批都覆盖八个领域。按操作链式训练前七遍依次集中学习各操作组，最后一遍混合。800 对替换、400 组、5 个种子。原题和材料效应是预测均方误差的差值。新材料正确率取自 IN 组的 2,000 题。相比静态混合，按操作链式训练的原题特异效应低约 38%，新材料正确率仅低 0.16 个百分点。补充比较中，相比分散短块，按操作链式训练的原题特异效应低约 16%，正确率高 0.22 个百分点，五个种子均有提升。均值接近不代表已证明等效。这项买家实验与上面的 15 种方法评测分开计算。')+'</p>';
 document.documentElement.lang=zh?'zh-CN':'en';
 el('lang').textContent=zh?'English':'中文';
 el('intro').textContent=L('36 shops, 9 Qwen models and 30 workflows. When is another purchase worth its cost?','36 家店铺、9 款基模、30 种采购合同。什么时候值得多买一单？');
 const e=board.find(r=>r.method==='Dynamic'),solo=board.find(r=>r.method==='Solo');
 el('one').innerHTML='<b>01 / FIXED SERVICE</b><h2>'+L('15 buyers under fixed service','固定服务下的 15 种方法')+'</h2>'+
 '<p>'+L('Dynamic versus Solo, per task. Both submitted on all 4,400 tasks.','下列变化均为 Dynamic 减去 Solo。两者对 4,400 道题均有提交。')+'</p>'+
 grid([[signed(e.delta_pp)+L(' pp',' 个百分点'),L('accuracy','正确率')],[signed(e.fee-solo.fee),L('micro-CNY per task','每题实付差，模拟微元')],[signed(e.cost_change_pct)+'%',L('relative spending','相对支出')]])+
 '<p>'+L('1,100 material clusters, five paired seeds and 1,000 simulated micro-CNY per task. Non-submissions count as incorrect. Each literature method is a restricted adaptation. Training feedback and feasible paths vary.',
 '1,100 个材料簇，五个配对种子，每题上限 1,000 模拟微元。未提交计错，费用按全部到达题平均。九种文献方法均为受限适配，训练反馈与可用路径有差异。')+'</p>'+
 '<p>'+L('<b>Best</b> and <ins>second best</ins> in each column. Read fee and calls together with submission rate.','每列 <b>最优</b>、<ins>次优</ins>，并列同标。请结合提交率解读低费用和低调用次数。')+'</p>'+
 table([L('Method','方法'),L('Accuracy ↑','正确率 ↑'),L('Fee ↓','均费 ↓'),L('Calls ↓','调用 ↓'),L('Submitted ↑','提交率 ↑'),L('Δ pp vs Solo','相对 Solo 百分点')],board.map(r=>[r.method,pct(r.score),r.fee.toFixed(2),r.calls.toFixed(2),coverage(r.done),signed(r.delta_pp)]),'methods')+
 '<details><summary>'+L('All 15 methods by evaluation split','查看 15 种方法的分区正确率')+'</summary>'+
 table([L('Method','方法'),L('New material','新材料')+' · 2,000',L('Held source','留来源')+' · 1,200',L('New combination','新组合')+' · 1,200',L('Link filter','去弱关联')+' · 4,324'],panels.map(v=>[v[0],...v.slice(1).map(pct)]))+
 '<p class="note">'+L('The last column filters the same recorded trajectories for broader links to training, development or calibration. No tasks are added. BEST-Route never chose K88. CAP abstained on 1,895 of 4,400 tasks per seed.',
 '最右列在相同轨迹中去掉与拟合、开发或校准存在宽口径关联的题，子集不重复计数。BEST-Route 没有选择 K88。CAP 每个种子在 4,400 题中主动停购 1,895 题。')+'</p></details>';
 el('two').innerHTML='<b>02 / TRY A POLICY</b><h2>'+L('Buy once or extract first?','直接作答，还是先提取？')+'</h2><p>'+L('Randomly choose Qwen3.5-27B direct or Qwen3.5-9B extraction and synthesis. The slider changes the expected mix across all tasks. No shared wallet or hard cap.','在 Qwen3.5-27B 直答和 Qwen3.5-9B 提取后汇总之间随机选择。拖动滑块查看统一比例下的期望值。这里没有共享钱包或单题硬上限。')+'</p>';
 el('lbl').textContent=L('Fixed workflow share','固定分工比例');mix();
 const rows=market.filter(r=>r.measure=='UG');
 const price=r=>market.find(v=>v.strategy===r.strategy&&v.scale===r.scale&&v.measure==='fee');
 const interval=r=>'['+(+r.lo).toFixed(2)+', '+(+r.hi).toFixed(2)+']';
 el('three').innerHTML='<b>03 / SHARED MARKET</b><h2>'+L('Audited market · change in qualified answers per 40 tasks','受监管市场 · 每 40 题全链合格答对数变化')+'</h2>'+
 '<p class="note">'+L('The public replay uses compliant sellers and defaults to 12,000. These archived audited wallets instead use 15,200 simulated micro-CNY for 40 tasks. Each row compares Dynamic with Solo. A negative fee difference means spending less per task.','公开六席重放使用履约卖家，默认钱包为 12,000。下表为归档的受监管市场，标准钱包为 15,200 模拟微元，覆盖 40 题。每行都用 Dynamic 减去 Solo。费用为每题实付差，负值代表节省。')+'</p>'+
 table([L('Buyer vs Solo','相对 Solo'),L('Budget','预算'),'Δ UG@40','95% CI',L('Δ fee/task','每题实付差'),'95% CI'],rows.map(r=>[r.strategy,r.scale+'×',signed(+r.estimate),interval(r),signed(+price(r).estimate),interval(price(r))]),'wallet')+
 '<p>'+L('Correctness and full-chain compliance both count. Intervals are archived paired estimates. The standard-budget joint quality and savings test for Dynamic did not pass after correction (p = 0.058).','内容正确且整条采购链履约才计分。区间来自归档的配对估计。标准钱包下 Dynamic 同时提质省费的联合检验校正后 p = 0.058，未通过。')+'</p>';
 el('foot').textContent=L('Open reanalysis of previously studied materials. Only 186 of these 4,400 questions were original upstream questions. None of the five transfer hypotheses passed Holm correction.','开放复验。4,400 题中仅 186 题为上游原问。迁移研究五项主检验均未通过 Holm 校正。');
}
el('lang').onclick=()=>{zh=!zh;draw()};el('mix').oninput=mix;el('limit').oninput=filterMean;el('full').onchange=filterMean;draw();
</script></html>"""
