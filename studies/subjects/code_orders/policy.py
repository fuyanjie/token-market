import csv,json
from collections import defaultdict
from pathlib import Path
from tasks import tasks,family
BUDGET=60
prices={"3":3,"7":5}
historical={"representation":["十六进制上限","定宽加法","布尔表达式","循环入口条件"],"collection":["列表最小值","姓名查找","负索引","书名去重排序"],"algorithm":["最短环","最小生成树","最近公共祖先","递推求值"],"count":["嵌套计数"]}
def plan():
    history=list(csv.DictReader(open("../code_delivery/pairs.csv")))
    gains={}
    for f,labels in historical.items():
        g={m:[int(r["accepted"]) for r in history if r["model"]==m and r["title"] in labels] for m in prices}
        assert len(g["3"])==len(g["7"])==len(labels)
        gains[f]=(sum(g["7"])-sum(g["3"]))/len(labels)
    queue=list(tasks)
    ranks=sorted(queue,key=lambda k:-gains[family[k]])
    upgrades=set(ranks[:(BUDGET-3*len(queue))//2])
    return {k:("7" if k in upgrades else "3") for k in queue}
if __name__=="__main__":
    Path("plan.json").write_text(json.dumps(plan(),indent=2))
