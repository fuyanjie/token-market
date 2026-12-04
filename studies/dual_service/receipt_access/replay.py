"""Offline paired Qwen-service procurement with private or pooled verified history."""
import csv
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
DUAL = HERE.parent
ROOT = DUAL.parent
SRC = ROOT.parent
sys.path.insert(0, str(SRC))
from tokenmarket.config import load_config
from tokenmarket.disclosure import QualityDisclosure

MODELS = ("3", "7")
QUOTES = {"3":100, "7":150}  # integer hundredths of a procurement unit
VERIFY = 5
SEED = 1202
BUDGETS = (80, 120, 144)


def save(name, rows):
    with (HERE / name).open("w") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def read_panel():
    items = [json.loads(l) for l in (DUAL / "orders.jsonl").read_text().splitlines()]
    indexed = {t["id"]:t for t in items}
    assert len(indexed) == len(items) == 192
    summary = {r["id"]:r for r in csv.DictReader((DUAL/"paired_results.csv").open())}
    assert set(summary) == set(indexed)
    outputs = {}
    for model in MODELS:
        cache = {}
        for file in sorted((DUAL/"outputs"/(model+"b")).glob("*.jsonl")):
            for line in file.read_text().splitlines():
                r = json.loads(line)
                key = r["pool_task_id"]
                assert key not in cache
                assert r["max_new_tokens"] == 1024 and r["gold"] == indexed[key]["gold"]
                assert r["raw_text"] and int(r["correct"]) == int(summary[key]["ok"+model])
                assert r["correct"] == (r["parsed_answer"] == r["gold"])
                assert (summary[key]["source"],summary[key]["split"]) == (indexed[key]["source"],indexed[key]["split"])
                cache[key] = r
        assert cache.keys() == indexed.keys()
        outputs[model] = cache
    for key in indexed:
        assert outputs["3"][key]["prompt_sha256"] == outputs["7"][key]["prompt_sha256"]
    return items, outputs


def scenario(items, outputs):
    config = load_config(str(SRC / "configs/v1.0/scale.yaml"))
    unit = json.loads((ROOT/"quality_settlement/base_market/results/calibration.json").read_text())["u"]
    buyers = [SimpleNamespace(id=b["id"], value_per_correct=b["value_per_correct"]/unit)
              for b in config["buyers"]]
    assert len(buyers)==6
    cal, history, test = ([t for t in items if t["split"]==s] for s in ("calibration","history","test"))
    assert (len(cal),len(history),len(test)) == (48,48,96)
    listing = {m:mean(outputs[m][t["id"]]["correct"] for t in cal) for m in MODELS}
    # Reconstruct the historical purchased service in dual_service/result.py.
    rng = random.Random(SEED)
    bought = {}
    for source in ("gsm8k","math500"):
        part = [t for t in history if t["source"]==source]
        rng.shuffle(part)
        for i,t in enumerate(part):
            bought[t["id"]] = MODELS[i%2]
    receipts = []
    for i,t in enumerate(history):
        m = bought[t["id"]]
        receipts.append((buyers[i%6].id,m,int(outputs[m][t["id"]]["correct"])))
    random.Random(SEED).shuffle(test)
    return buyers, listing, receipts, test


def replay(budget, access, buyers, listing, receipts, test, outputs):
    public = QualityDisclosure("tier")
    private = defaultdict(lambda:QualityDisclosure("tier"))

    def deliver(owner, model, correct):
        view = public if access=="public" else private[owner]
        view.count[model] += 1
        view.right[model] += correct

    for receipt in receipts:
        deliver(*receipt)
    cash = budget*100
    batch = []
    batch_no = 0
    ledger = []
    for i,t in enumerate(test):
        buyer = buyers[i%len(buyers)]
        view = public if access=="public" else private[buyer.id]
        # Hold the maximum fee liable for the open batch, released for a short tail.
        reserve = min(len(batch)+1,2)*VERIFY
        options = [(m,listing[m],price/100) for m,price in QUOTES.items() if price+reserve<=cash]
        record = dict(model="", clean=0, fee=0., unit_price=0., funds=cash/100,
                      prior3=view.count["3"], prior7=view.count["7"])
        ledger.append(record)
        if not options:
            continue
        choice = view.evaluate("tier",buyer,options)
        correct = int(outputs[choice][t["id"]]["correct"])
        record.update(model=choice,clean=correct,unit_price=QUOTES[choice]/100)
        cash -= QUOTES[choice]
        batch.append((buyer.id,choice,correct,record))
        if len(batch)==10:
            rng = random.Random(f"verify-{SEED}-{batch_no}")
            order = list(range(10))
            rng.shuffle(order)
            for j in order[:2]:
                owner,m,right,charged = batch[j]
                cash -= VERIFY
                charged["fee"] = VERIFY/100
                deliver(owner,m,right)
            batch.clear()
            batch_no += 1
        assert cash >= 0
    assert sum(r["fee"]>0 for r in ledger)==2*(sum(bool(r["model"]) for r in ledger)//10)
    assert abs(sum(r["unit_price"]+r["fee"] for r in ledger) - (budget-cash/100)) < 1e-8
    return ledger


def main():
    items,outputs = read_panel()
    buyers,listing,history,test = scenario(items,outputs)
    paired = []
    for i,t in enumerate(test):
        k=t["id"]
        paired.append(dict(order=i+1,id=k,source=t["source"],buyer=buyers[i%6].id,
                           gold=t["gold"],answer3=outputs["3"][k]["parsed_answer"],
                           answer7=outputs["7"][k]["parsed_answer"],
                           ok3=int(outputs["3"][k]["correct"]),ok7=int(outputs["7"][k]["correct"])))
    summary = []
    oracle = Counter((r["ok3"],r["ok7"]) for r in paired)
    print("outcome panel",oracle,"listing",listing)
    for budget in BUDGETS:
        logs = [replay(budget,a,buyers,listing,history,test,outputs) for a in ("private","public")]
        counts = Counter()
        for p,old,new in zip(paired,*logs):
            left,right=old["model"],new["model"]
            if left and right:
                category="same" if left==right else "switch"
            else:
                category="private_only" if left else "public_only" if right else "neither"
            delta=new["clean"]-old["clean"]
            if category in ("same","neither"):
                assert delta==0
            counts[category+"_n"]+=1
            counts[category]+=delta
            counts["rescued"]+=int(category=="switch" and delta==1)
            counts["lost"]+=int(category=="switch" and delta==-1)
            for label,r in (("private",old),("public",new)):
                for key,value in r.items():
                    p[f"b{budget}_{label}_{key}"]=value
            p[f"b{budget}_category"]=category
            p[f"b{budget}_delta"]=delta
        row = dict(budget=budget)
        for label,records in zip(("private","public"),logs):
            fees=sum(round(r["fee"]*100) for r in records)/100
            service=sum(round(r["unit_price"]*100) for r in records)/100
            row.update({label+"_filled":sum(bool(r["model"]) for r in records),
                        label+"_7b":sum(r["model"]=="7" for r in records),
                        label+"_qualified":sum(r["clean"] for r in records),
                        label+"_service":service,label+"_verify":fees,label+"_paid":service+fees})
        gap=row["public_qualified"]-row["private_qualified"]
        assert gap==counts["switch"]+counts["private_only"]+counts["public_only"]
        row.update(net=gap,switches=counts["switch_n"],rescued=counts["rescued"],lost=counts["lost"],
                   switch_net=counts["switch"],coverage_net=counts["private_only"]+counts["public_only"],
                   public_only=counts["public_only_n"],private_only=counts["private_only_n"])
        summary.append(row)
    save("paired_orders.csv",paired)
    save("summary.csv",summary)


if __name__=="__main__":
    main()
