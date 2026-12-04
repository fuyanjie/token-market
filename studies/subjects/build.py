"""Build a balanced English four-choice pilot from official MMLU, RACE and FinQA test files."""
import json
import random
import re
from collections import defaultdict
from pathlib import Path

FIELDS = {
    "math": ["elementary_mathematics", "high_school_mathematics", "college_mathematics"],
    "physics": ["conceptual_physics", "high_school_physics", "college_physics"],
    "cs": ["high_school_computer_science", "college_computer_science"],
    "history": ["high_school_world_history"],
    "reading": ["middle", "high"],
}
SPLITS = ["calibration"] * 6 + ["history"] * 8 + ["test"] * 12


def finance(raw):
    cells = defaultdict(list)
    for r in raw:
        q = r["qa"]
        a = str(q["answer"]).strip().replace(",", "")
        if not re.fullmatch(r"-?\d+(\.\d+)?%?", a) or not q["gold_inds"] or not all(k.startswith("table_") for k in q["gold_inds"]):
            continue
        steps = len(q["steps"])
        if steps < 1:
            continue
        number = float(a.rstrip("%"))
        unit = "%" if a.endswith("%") else ""
        digits = len(a.rstrip("%").partition(".")[2])
        rng = random.Random(r["id"])
        delta = max(10**(-digits), round(max(1, abs(number))*rng.choice([.08,.13,.21]),digits))
        anchor = rng.randrange(4)
        choices = [f"{number+(i-anchor)*delta:.{digits}f}{unit}" for i in range(4)]
        table = "\n".join(" | ".join(row) for row in r["table"])
        cells[f"ops_{min(steps,3)}"].append((r["id"],r["id"].split("/page_")[0],table+"\n"+q["question"], choices,anchor))
    return cells


def build(src):
    cells = {}
    for domain, levels in FIELDS.items():
        for level in levels:
            items = []
            for i,r in enumerate(json.loads((src/(level+".json")).read_text())["rows"]):
                x = r["row"]
                if domain == "reading":
                    q = x["article"]+"\n"+x["question"]
                    group, choices, correct = x["article"], x["options"], "ABCD".index(x["answer"])
                else:
                    q = group = x["question"]
                    choices, correct = x["choices"], x["answer"]
                items.append((f"{level}:{r['row_idx']}",group,q,choices,correct))
            cells[domain,level] = items
    for level,items in finance(json.loads((src/"fin.json").read_text())).items():
        cells["finance",level] = items
    rows, seen = [], set()
    # Reserve scarce advanced finance cases first. Each report/passage supplies at most one item.
    for (domain,level),items in sorted(cells.items(),reverse=True):
        rng = random.Random(f"20261204-{domain}-{level}")
        rng.shuffle(items)
        count = 0
        for ident,group,q,choices,correct in items:
            key = " ".join(group.lower().split())
            if key in seen or len(choices)!=4 or len(set(choices))!=4 or len(q)+sum(map(len,choices))>5600:
                continue
            seen.add(key)
            perm = list(range(4)); rng.shuffle(perm)
            rows.append(dict(id=ident,domain=domain,level=level,split=SPLITS[count],question=q,
                             choices=[choices[j] for j in perm],gold=perm.index(correct)))
            count+=1
            if count==len(SPLITS):break
        if count!=len(SPLITS):raise ValueError((domain,level,count))
    # History exam items can share a source excerpt. Allocate the entire excerpt to one split.
    passages = defaultdict(list)
    for row in rows:
        if row["domain"] == "history":
            passages[row["question"].rsplit("\n",1)[0].strip()].append(row)
    capacities = {"calibration":6,"history":8,"test":12}
    for group in sorted(passages.values(), key=lambda g:-len(g)):
        split = next(s for s,n in capacities.items() if n>=len(group))
        capacities[split] -= len(group)
        for row in group:row["split"]=split
    assert not any(capacities.values())
    for row in rows:
        domain = row["domain"]
        row["language"] = "en"
        row["answer_format"] = "four_choice"
        row["source"] = {"finance":"FinQA","reading":"RACE"}.get(domain,"MMLU")
        row["input_form"] = {"finance":"financial table", "reading":"passage and question",
                             "history":"historical source and question"}.get(domain,"exam question")
        row["level_basis"] = {"finance":"gold program operation count", "reading":"exam school level"}.get(
            domain, "source exam category")
    return rows


if __name__=="__main__":
    import sys
    rows=build(Path(sys.argv[1]))
    Path("items.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
