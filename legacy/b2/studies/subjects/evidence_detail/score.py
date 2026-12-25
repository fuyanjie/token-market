"""Summarize paired changes on the original held-out questions."""
from collections import defaultdict
import csv
from pathlib import Path
from prepare import load

# Human coded on the 36 finance test questions. A period comparison needs values
# for distinct dates; an as-of date that only selects one column does not qualify.
period=set("AMAT/2013 ETR/2017 BKNG/2016 GPN/2013 BLK/2015 HUM/2017 BLK/2012 JPM/2008 AON/2015 MSI/2007 DRE/2008 AOS/2010 LMT/2015 MRO/2004 LMT/2012 UNP/2007 DRE/2012 MO/2014 LMT/2016 ADBE/1999 RSG/2012".split())
# Base of a relative change or conventional ratio has to be inferred.
infer_base=set("BKNG/2016 AOS/2010 LMT/2015 MRO/2004 LMT/2012 UNP/2007 DRE/2012 MO/2014 CDW/2017".split())
models=["0.5","1.5","3","7"]
items={r["id"]:r for r in load("items.jsonl")}
ann={r["id"]:r for r in load("annotations.jsonl")}
rows=[]
for m in models:
    before={r["id"]:r["pred"] for r in load("../preds/"+m+".jsonl")}
    after={r["id"]:r["pred"] for r in load("preds/"+m+".jsonl")}
    assert after.keys()==items.keys()
    for i,r in items.items():
        key=i.split("/page")[0]
        a=ann[i]
        rows.append(dict(id=i,domain=r["domain"],model=m,evidence=a["evidence"],level=r["level"],
                         period=int(key in period) if r["domain"]=="finance" else "",
                         implicit_ratio_base=int(key in infer_base) if r["domain"]=="finance" else "",
                         original=int(before[i]==r["gold"]),changed=int(after[i]==r["gold"])))
with open("pairs.csv","w") as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
lines=["# 财报取数与世界史证据试测","","同一题的选项、顺序、判分和四个模型固定。财报从完整表格改为表头加 FinQA 标注证据行；历史从完整材料改为仅保留问句和选项。表中箭头左边为原题、右边为改题的答对数。每模型题数列也是每格的分母。","",
"| 组别 | 每模型题数 | 0.5B | 1.5B | 3B | 7B |","|---|---:|---:|---:|---:|---:|"]
for name,k,v in [("财报合计","domain","finance"),("单证据行","evidence","one_row"),("多证据行","evidence","multiple_rows"),("跨期取数","period",1),("需推断增长率或常规比率的分母","implicit_ratio_base",1),("世界史合计","domain","history"),("材料内取证","evidence","direct"),("历史背景解释","evidence","context"),("与材料外人物或制度比较","evidence","external_comparison"),("综合两份材料","evidence","two_sources")]:
    xs=[r for r in rows if r[k]==v]
    cells=[]
    for m in models:
        g=[r for r in xs if r["model"]==m]
        cells.append(f"{sum(r['original'] for r in g)} → {sum(r['changed'] for r in g)}")
    lines.append("| "+" | ".join([name,str(len(xs)//4)]+cells)+" |")
lines+=["","跨期、分母和证据行标注可重叠。聚焦证据行使用事后参考标注，仅供诊断，不进入买家选商。世界史去史料衡量完整材料对答题的净作用，仍可能依靠选项及背景知识猜对。财报分数按原题的标准选项判。","","## 题源质量","","直接复算能发现 FinQA 的参考程序有时含多余步骤。例如 ETR/2017 的两期均值为 (705.4 + 703.1) / 2 = 704.25，标准答案正确，参考程序执行得到 705.25。AON/2015 的三期均值约为 79.3，参考程序得到 61。两题在现有题池均被分入至少三步组。参考程序长度可以保留作元数据；设计难度应按合理解法及证据定位要求另标。","","[逐题配对结果](pairs.csv) · [证据类型及参考行号](annotations.jsonl)"]
Path("RESULTS.md").write_text("\n".join(lines)+"\n")
