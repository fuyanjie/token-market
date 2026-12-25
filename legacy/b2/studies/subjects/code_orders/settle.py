import csv,json,sys
from pathlib import Path
from tasks import tasks,family
from policy import prices,BUDGET,plan
sys.path.append("../code_delivery")
from judge import check,records
picks=json.loads(Path("plan.json").read_text())
assert picks==plan()
results={}
for m in prices:
    predictions=records("code/"+m+".jsonl")
    assert predictions.keys()==tasks.keys()
    for k,(_,_,cases) in tasks.items():
        n,msg=check(predictions[k]["text"],cases)
        results[k,m]=(int(n==len(cases)),n,len(cases),msg)
def save(name,rows):
    with open(name,"w") as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
rows=[];totals=[]
for rule in ["all3","all7","history"]:
    paid=0;successes=0;count=0
    for k,(title,_,_) in tasks.items():
        m=picks[k] if rule=="history" else rule[-1]
        bought=paid+prices[m]<=BUDGET
        if bought:
            paid+=prices[m];successes+=results[k,m][0];count+=1
        rows.append(dict(rule=rule,id=k,title=title,model=m if bought else "",paid=prices[m] if bought else 0,accepted=results[k,m][0] if bought else "",balance=BUDGET-paid))
    totals.append(dict(rule=rule,budget=BUDGET,paid=paid,filled=count,accepted=successes))
save("ledger.csv",rows);save("totals.csv",totals)
audit=[dict(id=k,title=t[0],family=family[k],selected=picks[k],accepted3=results[k,"3"][0],accepted7=results[k,"7"][0],tested=results[k,"3"][2],passed3=results[k,"3"][1],passed7=results[k,"7"][1],detail3=results[k,"3"][3],detail7=results[k,"7"][3]) for k,t in tasks.items()]
save("paired.csv",audit)
lines=["# 历史回执与独立编程订单","","同一队列 16 单，预算 60，报价 3 和 5。全部隐藏用例通过才算合格。","","| 策略 | 实付 | 成交 | 合格 |","|---|---:|---:|---:|"]
for r in totals:lines.append("| {rule} | {paid} | {filled} | {accepted} |".format(**r))
lines+=["","| MBPP | 订单 | 历史选商 | 3B 合格 | 7B 合格 |","|---|---|---|---|---|"]
for r in audit:lines.append("| {id} | {title} | {selected}B | {accepted3} | {accepted7} |".format(**r))
lines+=["","原 13 单的配对验收按四类汇总，7B 比 3B 净增合格率为：表示与条件判断 2/4，集合与查找 1/4，算法与递推 1/4，简单计数 0/1。先保证 16 单都能购买，再将六个名额按历史净增率分配，同分按队列顺序。每个订单类别根据题面确定。未购买的模型输出仅供事后评测。","","题目来自 [Google MBPP sanitized](https://github.com/google-research/google-research/tree/master/mbpp)，补充函数签名、边界条件和本次专用隐藏用例。沿用上一轮 CPU 贪心解码、512 个新 token 和相同验收器。","","[逐单账本](ledger.csv) · [配对验收及失败原因](paired.csv) · [题源](sources.json) · [事前选商](plan.json)"]
Path("RESULTS.md").write_text("\n".join(lines)+"\n")
