"""Prepare evidence annotations and paired prompts for held-out orders."""
import json
from pathlib import Path
from collections import Counter

def load(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines()]

def dump(path, rows):
    Path(path).write_text("".join(json.dumps(x)+"\n" for x in rows))

def prepare(fin_path):
    sources={x["id"]:x for x in json.loads(Path(fin_path).read_text())}
    direct={36,69,99,91,97,77,10,41}
    contextual={96,24,83,19,95,4,12,50,63,62,64,68,30}
    external_comparison={71,92,66,55}
    two_sources={51}
    annotations=[]; paired=[]
    for x in load("../items.jsonl"):
        if x["domain"] not in ("history","finance"):continue
        passage, question=x["question"].rsplit("\n",1)
        a={k:x[k] for k in ("id","split","domain","level")}
        if x["domain"]=="history":
            i=int(x["id"].split(":")[-1])
            a["evidence"]=next(k for k,g in [("direct",direct),("context",contextual),("external_comparison",external_comparison),("two_sources",two_sources)] if i in g)
            prompt=question
        else:
            s=sources[x["id"]]; rows=sorted(int(k.split("_")[1]) for k in s["qa"]["gold_inds"])
            a["data_rows"]=rows
            a["evidence"]="one_row" if len(rows)==1 else "multiple_rows"
            a["steps"]=len(s["qa"]["steps"])
            prompt="\n".join(" | ".join(s["table"][i]) for i in sorted(set([0]+rows)))+"\n"+question
        annotations.append(a)
        if x["split"]=="test":
            paired.append(dict(x,question=prompt))
    assert len(paired)==48
    dump("annotations.jsonl",annotations);dump("items.jsonl",paired)

if __name__=="__main__":
    import sys
    prepare(sys.argv[1])
