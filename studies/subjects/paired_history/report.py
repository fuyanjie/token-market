import csv,json
from pathlib import Path
def load(path):
    return {x["id"]:x for x in map(json.loads,Path(path).read_text().splitlines())}
items=load("items.jsonl")
lines=["# 双史料比较与细分标签采购试测","","6 道新编配对题，取自 MMLU 高中世界史的 12 段材料。每题四个选项由两份材料各自的两种解读交叉组成，保留问句和选项，只改变材料可见性。四种展示复用同一底题。","","| 模型 | 双材料 | 只看 A | 只看 B | 无材料 |","|---|---:|---:|---:|---:|"]
for m in ("0.5","1.5","3","7"):
    pred=load("preds/"+m+".jsonl")
    assert pred.keys()==items.keys()
    row=[sum(x["gold"]==pred[i]["pred"] for i,x in items.items() if i.endswith("/"+v)) for v in ("both","a","b","none")]
    lines.append("| "+m+"B | "+" | ".join(str(v)+"/6" for v in row)+" |")
lines+=["","## 同预算采购","","在原六学科 168 个订单上沿用原报价、历史回执、校准集和预算。比较按学科和进一步按订单类型估计质量。历史按证据任务分类，财报仅按问句中的均值、比例类表达和其他任务分类；未使用财报参考行号。细分估计用权重为 8 的学科先验平滑。新编 6 道题仅用于检验材料作用。","","| 报价 | 规则 | 实付 | 成交 | 答对 |","|---|---|---:|---:|---:|"]
for r in csv.DictReader(open("replay.csv")):
    rule={"subject":"学科","fine":"细分"}[r["rule"]];p={"equal":"同价","tiered":"阶梯价"}[r["price"]]
    lines.append(f"| {p} | {rule} | {r['paid']} | {r['n']} | {r['correct']} |")
lines+=["","[新题及原题源行号](items.jsonl) · [逐单选商](orders.csv) · [编题脚本](build.py)"]
Path("RESULTS.md").write_text("\n".join(lines)+"\n")
