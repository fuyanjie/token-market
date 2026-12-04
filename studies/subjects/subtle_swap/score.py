import csv,json
from pathlib import Path

def load(name):
    return {r["id"]:r for r in map(json.loads,Path(name).read_text().splitlines())}

items=load("items.jsonl")
models=["0.5","1.5","3","7"]
pred={m:load("preds/"+m+".jsonl") for m in models}
assert all(p.keys()==items.keys() for p in pred.values())
groups={r["case"]:r["title"] for r in map(json.loads,Path("sources.jsonl").read_text().splitlines())}
rows=[]
lines=["# 相近立场与政策细节：史料替换测试","","新增 8 个议题，每题单独提交两版。表中两个字母依次为第一版和第二版的选项。作者与出处仅在题外保存。","","| 题目 | 正确选项 | 0.5B | 1.5B | 3B | 7B |","|---|---|---|---|---|---|"]
for key,label in groups.items():
    ids=[key+"/1",key+"/2"]
    a,b=[items[i] for i in ids]
    assert a["choices"]==b["choices"] and a["gold"]!=b["gold"]
    l,r=[v["question"].splitlines() for v in (a,b)]
    assert l[0]==r[0] and l[2:]==r[2:] and l[1]!=r[1]
    gold=[a["gold"],b["gold"]]
    def letters(v):return " / ".join("ABCD"[x] for x in v)
    cells=[label,letters(gold)]
    for m in models:
        p=[pred[m][i]["pred"] for i in ids]
        rows.append(dict(case=key,model=m,gold=letters(gold),prediction=letters(p),both=int(p==gold),same=int(p[0]==p[1])))
        cells.append(letters(p))
    lines.append("| "+" | ".join(cells)+" |")
with open("pairs.csv","w") as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
lines+=["","| 模型 | 两版都对 | 两版同选 |","|---|---:|---:|"]
for m in models:
    g=[r for r in rows if r["model"]==m]
    lines.append(f"| {m}B | {sum(r['both'] for r in g)}/8 | {sum(r['same'] for r in g)}/8 |")
lines+=["","[题面及标准答案](items.jsonl) · [原始史料出处](sources.jsonl) · [逐组结果](pairs.csv)"]
Path("RESULTS.md").write_text("\n".join(lines)+"\n")
