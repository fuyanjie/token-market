import csv
from pathlib import Path

def read(name):
    with open(name) as f:return list(csv.DictReader(f))

models=["0.5","1.5","3","7"]
cn=dict(math="数学",physics="物理",cs="计算机科学",history="世界史",reading="英语阅读",finance="财报读表")
lvl=dict(elementary_mathematics="基础数学",high_school_mathematics="高中数学",college_mathematics="大学数学",
         conceptual_physics="概念物理",high_school_physics="高中物理",college_physics="大学物理",
         high_school_computer_science="高中计算机",college_computer_science="大学计算机",
         high_school_world_history="高中世界史（史料）",middle="初中阅读",high="高中阅读",
         ops_1="1 步",ops_2="2 步",ops_3="至少 3 步")
domains=read("subjects.csv")
levels=read("levels.csv")
routing=read("routing.csv")
lines=["# 多学科采购试测","", "四个 Qwen2.5-Instruct 模型在相同的 168 道留出题上选择答案。每个模型另有 84 道校准和 112 道历史题的输出，历史账本只公开每题一家店的结果。本批共 364 道独立题目、1,456 笔真实模型预测。", "",
       "## 学科与难度", "", "表中模型列均为答对题数。末列统计四个模型中同时有人答对、有人答错的题数。", "",
       "| 学科 | 留出题 | 0.5B | 1.5B | 3B | 7B | 模型间有对有错 |","|---|---:|---:|---:|---:|---:|---:|"]
def values(r):return " | ".join(str(r[k]) for k in ["n",*models,"disagree"])
for d in cn:
    r=next(r for r in domains if r["domain"]==d)
    lines.append(f"| {cn[d]} | {values(r)} |")
totals={k:sum(int(r[k]) for r in domains) for k in ["n",*models,"disagree"]}
lines.append(f"| 合计 | {values(totals)} |")
lines+=["","| 题目分层 | 测试题 | 0.5B | 1.5B | 3B | 7B | 模型间有对有错 |","|---|---:|---:|---:|---:|---:|---:|"]
for k in lvl:
    r=next(r for r in levels if r["level"]==k)
    lines.append(f"| {lvl[k]} | {values(r)} |")
lines+=["","## 在相同预算下选商","","| 报价 | 选商依据 | 预算 | 实付 | 成交 | 实际答对 | 同分名额随机分配的期望答对数 |","|---|---|---:|---:|---:|---:|---:|"]
for r in routing:
    rr="等价" if r["regime"]=="equal" else "阶梯价"
    rule="总体记录" if r["rule"]=="overall" else "按学科记录"
    lines.append(f"| {rr} | {rule} | {r['budget']} | {r['paid']} | {r['n']} | {r['correct']} | {float(r['expected_correct']):.2f} |")
for r in read("effects.csv"):
    regime="等价" if r["regime"]=="equal" else "阶梯价"
    lines+=["",f"{regime}条件下，分科选商比总体选商的期望正确份数相差 {float(r['delta']):+.2f} 份，条件 95% 重抽区间为 [{float(r['low']):+.2f}, {float(r['high']):+.2f}] 份。"]
lines+=["","[题源、抽样、难度与采购设计](METHODS.md) · [逐题采购记录](orders.csv) · [可见历史](visible_history.csv) · [分科成绩](subjects.csv) · [各难度成绩](levels.csv)",""]
Path("RESULTS.md").write_text("\n".join(lines))
