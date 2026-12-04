"""Score the first submitted Python block or the entire plain-text submission."""
import csv,json,math,re,subprocess,sys,tempfile
from pathlib import Path
from tasks import tasks

def records(path):
    return {r["id"]:r for r in map(json.loads,Path(path).read_text().splitlines())}

def check(text,cases):
    block=re.search(r"^`{3}(?:python3?|py)?[ \t]*\n(.*?)^`{3}[ \t]*$",text,re.M|re.S|re.I)
    code=block.group(1) if block else text
    with tempfile.TemporaryDirectory() as d:
        Path(d,"solution.py").write_text(code)
        harness="""import json,math,sys,copy
from solution import solve
results=[]
for args,expected in json.load(sys.stdin):
    try:
        got=solve(*copy.deepcopy(args))
        if type(expected) is float:
            ok=type(got) in (float,int) and math.isclose(got,expected,abs_tol=1e-7,rel_tol=0)
        else:
            ok=type(got) is type(expected) and got==expected
        results.append(bool(ok))
    except Exception:
        results.append(False)
print(json.dumps(results))
"""
        Path(d,"run.py").write_text(harness)
        try:
            p=subprocess.run([sys.executable,"-E","run.py"],cwd=d,input=json.dumps(cases),text=True,capture_output=True,timeout=5)
            if p.returncode:return 0,p.stderr.splitlines()[-1][:180] if p.stderr else "execution failed"
            passed=json.loads(p.stdout.strip())
            return sum(passed),"ok" if all(passed) else "failed tests "+",".join(str(i+1) for i,b in enumerate(passed) if not b)
        except (subprocess.TimeoutExpired,ValueError) as e:return 0,type(e).__name__

def main():
    items=records("items.jsonl")
    models=["0.5","1.5","3","7"]
    rows=[]
    for m in models:
        mc=records("preds/"+m+".jsonl");sub=records("code/"+m+".jsonl")
        assert mc.keys()==sub.keys()==items.keys()==tasks.keys()
        for key,(title,spec,cases) in tasks.items():
            hits,status=check(sub[key]["text"],cases)
            rows.append(dict(id=key,title=title,model=m,choice=int(mc[key]["pred"]==items[key]["gold"]),accepted=int(hits==len(cases)),passed=hits,total=len(cases),detail=status))
    with open("pairs.csv","w") as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
    lines=["# 计算机订单：选择与交付","","13 道底题，对照原选择题与同一知识点的 Python 函数实现。每题每模型只交一次，全部隐藏用例通过才计一份合格代码。模型使用相同的贪心解码和 512 个新 token 上限。","","| 模型 | 选择正确 | 代码合格 | 选择对但代码未过 | 选择错但代码过 |","|---|---:|---:|---:|---:|"]
    for m in models:
        g=[r for r in rows if r["model"]==m]
        vals=[sum(r["choice"] for r in g),sum(r["accepted"] for r in g),sum(r["choice"] and not r["accepted"] for r in g),sum(r["accepted"] and not r["choice"] for r in g)]
        lines.append("| "+m+"B | "+" | ".join(map(str,vals))+" |")
    lines+=["","每格依次为选择题、代码验收。","","| 题目 | 0.5B | 1.5B | 3B | 7B |","|---|---|---|---|---|"]
    for key,(title,_,_) in tasks.items():
        cells=[title]
        for r in rows:
            if r["id"]==key:cells.append("/".join("对" if r[k] else "错" for k in ["choice","accepted"]))
        lines.append("| "+" | ".join(cells)+" |")
    lines+=["","[原题](items.jsonl) · [编程规格和隐藏用例](tasks.py) · [逐次交付结果](pairs.csv)"]
    Path("RESULTS.md").write_text("\n".join(lines)+"\n")
if __name__=="__main__":main()
