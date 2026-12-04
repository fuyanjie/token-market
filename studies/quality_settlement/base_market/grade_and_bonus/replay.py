"""Recover pre-purchase tiers and paired settlement accounts from the v9 cached market."""
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "receipt_access"))
import study as access

market = access.market
base = market.base


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    rows = list(rows)
    opener = gzip.open if name.endswith(".gz") else open
    with opener(HERE / name, "wt") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class VisibleGrades(access.ReceiptViews):
    def evaluate(self, mode, buyer, options, task_type=None):
        sid = super().evaluate(mode, buyer, options, task_type)
        n = self.count[sid]
        tier = "unrated"
        if n:
            rates = sorted(self.right[s] / self.count[s] for s, _, _ in options if self.count[s])
            cuts = [rates[(len(rates)-1)*j//3] for j in (1, 2)]
            tier = ("low", "mid", "high")[sum(self.right[sid]/n > cut for cut in cuts)]
        self.at_purchase = dict(tier=tier, prior_labels=n, score=self.last_score)
        return sid


class GradeBook(access.AccessBook):
    def __init__(self, seed):
        super().__init__(seed, "public")
        self.history = VisibleGrades("public")
        self.grades = {}

    def trade(self, i, buyer, t, correct, revealed, actual, rec):
        self.grades[i] = self.history.at_purchase.copy()
        super().trade(i, buyer, t, correct, revealed, actual, rec)


def grade_orders():
    archive = {(int(r["seed"]), int(r["step"])): r for r in
               read(ROOT/"receipt_access/orders.csv.gz") if r["policy"] == "public"}
    filled = []
    for seed in base.TEST:
        book = GradeBook(seed)
        rows, _ = market.run_market(seed, "random", book)
        for r in rows:
            old = archive[seed, r["step"]]
            for key in ("buyer", "task", "kind", "filled", "seller", "correct", "attack", "clean", "receipt", "cross"):
                assert old[key] == ("" if r[key] is None else str(r[key])), (seed, r["step"], key)
            if r["filled"]:
                grade = book.grades[r["step"]]
                assert grade["prior_labels"] == int(old["own_labels"]) + int(old["other_labels"])
                filled.append(dict(seed=seed, step=r["step"], seller=r["seller"], kind=r["kind"],
                                   cross=int(r["cross"]), correct=r["correct"], clean=r["clean"], **grade))
    save("grade_orders.csv.gz", filled)
    return filled


def grade_tables(rows):
    totals = defaultdict(Counter)
    strata = defaultdict(Counter)
    for r in rows:
        key = r["tier"], r["cross"]
        totals[key].update({k:r[k] for k in ("correct", "clean", "prior_labels", "score")})
        totals[key]["filled"] += 1
        s = strata[r["tier"], r["seed"], r["seller"], r["kind"], r["cross"]]
        s.update(n=1, correct=r["correct"], clean=r["clean"])
    save("grades.csv", (dict(tier=t, cross=x, **c) for (t,x),c in sorted(totals.items())))
    matched = []
    for (tier,seed,sid,kind,side), a in list(strata.items()):
        b = strata.get((tier,seed,sid,kind,1))
        if side or not b:
            continue
        w = min(a["n"], b["n"])
        matched.append(dict(tier=tier,seed=seed, seller=sid,kind=kind, home=a["n"],cross=b["n"],weight=w,
                            **{k:w*(b[k]/b["n"]-a[k]/a["n"]) for k in ("correct","clean")}))
    save("overlap_cells.csv",matched)
    output = []
    draws = np.random.default_rng(20261203).integers(0,len(base.TEST),(10000,len(base.TEST)))
    for tier in ("unrated","low","mid","high"):
        group = [r for r in matched if r["tier"]==tier]
        arr = np.array([[sum(r[k] for r in group if r["seed"]==s) for k in ("weight","correct","clean")]
                        for s in base.TEST])
        samples = arr[draws].sum(axis=1)
        samples = samples[samples[:,0]>0]
        result = dict(tier=tier, home=sum(r["home"] for r in group), cross=sum(r["cross"] for r in group),
                      weight=int(arr[:,0].sum()), cells=len(group), markets=int((arr[:,0]>0).sum()))
        for i,k in enumerate(("correct","clean"),1):
            result[k] = 100*arr[:,i].sum()/arr[:,0].sum()
            result[k+"_lo"],result[k+"_hi"] = np.percentile(100*samples[:,i]/samples[:,0], [2.5,97.5])
        output.append(result)
    save("matched_grades.csv",output)


def bonus_tables():
    old = {(int(r["seed"]),r["contract"]):r for r in read(ROOT/"threshold/markets.csv")
           if float(r["v"])==.2 and int(r["delay"])==4}
    test = {(int(r["seed"]),r["task"],r["seller"]):r for r in read(ROOT/"threshold/test_orders.csv")}
    rate = 22 / 480
    schema = json.loads((base.OUT/"schema.json").read_text())
    base.LOCK["penalty_expect"] *= rate / .1
    base.BASE["market"]["audited"]["audit_rate"] = rate
    base.cfg_for.cache_clear()
    account = defaultdict(Counter)
    paired = []
    candidates = set()
    for seed in base.TEST:
        with gzip.open(base.OUT/f"orders_{seed}.jsonl.gz","rt") as f:
            reference = [dict(zip(schema,row)) for line in f if (row:=json.loads(line))[0]=="reference"]
        for scenario,v,lag,route in (("fixed",1.,0,reference),("budgeted",.2,4,None)):
            pair = []
            for arm in "BC":
                rows, book = base.run(seed,arm,v,lag,1,.05,fixed=route)
                if scenario=="budgeted":
                    for k in ("fill","clean","correct","bonus","cost","wrong_contract_bonus"):
                        assert abs(base.metrics(rows,book)[k]-float(old[seed,arm][k]))<1e-7,(seed,arm,k)
                pair.append(rows)
            for i,(x,y) in enumerate(zip(*pair)):
                assert x["task_id"]==y["task_id"]
                a,b = x["status"]=="allowed",y["status"]=="allowed"
                same = a and b and x["seller_id"]==y["seller_id"]
                if scenario=="fixed":
                    assert x["seller_id"]==y["seller_id"]==reference[i]["seller_id"] and a==b
                    if b and y["target"]:
                        key = seed,y["task_id"],y["seller_id"]
                        candidates.add(key)
                        assert x["downgrade"] and not y["downgrade"]
                        assert x["correct"]==int(test[key]["cheap"]) and y["correct"]==int(test[key]["honest"])
                good_a = int(a and x["correct"] and x["attack_mode"]=="none")
                good_b = int(b and y["correct"] and y["attack_mode"]=="none")
                changed = bool(same and x["attack_mode"]!="none" and y["attack_mode"]=="none")
                effect = "same" if same else "switch" if a and b else "only_C" if b else "only_B" if a else "neither"
                earned = y.get("earned",0) if b else 0
                if not earned:
                    category = "unpaid"
                elif y["attack_mode"]!="none":
                    category = "breach_paid"
                elif changed:
                    category = "changed_paid"
                elif same:
                    category = "already_compliant_paid"
                else:
                    category = "no_same_seller_comparison_paid"
                r=dict(scenario=scenario,seed=seed,step=i,task=x["task_id"],seller_B=x["seller_id"],seller_C=y["seller_id"],
                       attack_B=x["attack_mode"] if a else "",attack_C=y["attack_mode"] if b else "",
                       effect=effect,category=category,changed=int(changed),correct_B=int(a and x["correct"]),
                       correct_C=int(b and y["correct"]),clean_B=good_a,clean_C=good_b,
                       fixed_fee=x.get("fixed_fee",0) if a else 0,bonus=earned)
                paired.append(r)
                account[scenario,category].update(n=1,bonus=earned,changed=changed,clean_B=good_a,clean_C=good_b)
    assert candidates==set(test)
    save("bonus_orders.csv.gz",paired)
    save("bonus_categories.csv",(dict(scenario=s,category=k,**v) for (s,k),v in sorted(account.items())))
    by_effect=defaultdict(Counter)
    for r in paired:
        by_effect[r["scenario"],r["effect"]].update({k:r[k] for k in ("changed","clean_B","clean_C","fixed_fee","bonus")})
        by_effect[r["scenario"],r["effect"]]["requests"]+=1
    save("purchase_effects.csv",(dict(scenario=s,effect=k,**v) for (s,k),v in sorted(by_effect.items())))


if __name__=="__main__":
    grade_tables(grade_orders())
    bonus_tables()
