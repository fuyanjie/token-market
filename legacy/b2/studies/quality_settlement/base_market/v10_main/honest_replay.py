"""Measure order-level identity alerts and paired seller-list effects under honest sampling."""
import csv
import gzip
import json
import random
import sys
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from statistics import mean

import numpy as np

HERE = Path(__file__).resolve().parent
STRESS = HERE.parent / "t4_identity_stress"
sys.path.insert(0, str(STRESS))
import run_stress as stress


def read(folder, name):
    with (gzip.open if name.endswith(".gz") else open)(folder/name, "rt") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE/name).open("w") as f:
        w = csv.DictWriter(f,rows[0])
        w.writeheader()
        w.writerows(rows)


def main():
    refs = stress.reference_table()
    gold = {t.task_id:t.gold for t in stress.base.PK}
    draws = {}
    direct = defaultdict(Counter)
    for p in sorted((HERE/"honest_outputs").glob("*.jsonl")):
        for line in p.read_text().splitlines():
            r = json.loads(line)
            model = f"Qwen/Qwen2.5-{r['size']}B-Instruct"
            task, draw, answer = r["task"], r["draw"], r["answer"]
            key = model, task, draw
            assert key not in draws
            draws[key] = answer
            comparison = stress.compare_output(model, answer, refs[task])
            c = direct[r["size"], draw]
            c.update(deliveries=1, different=int(answer != refs[task][model]),
                     alternate=int(comparison == "alternate"), correct=int(answer == gold[task]),
                     testable=int(None not in refs[task].values() and len(set(refs[task].values())) == 2))
    assert len(draws) == 2*80*3
    save("honest_generations.csv", [dict(size=s,draw=d,**c) for (s,d),c in sorted(direct.items())])

    inputs, truth = defaultdict(list), defaultdict(list)
    for r in read(STRESS, "buyer_evidence.csv.gz"):
        for k in ("receipt_at","receipt_wrong","step","seed","answer"):
            r[k] = int(r[k]) if r[k] != "" else None
        inputs[r["seed"]].append(r)
    for r in read(STRESS, "evaluator_trades.csv.gz"):
        truth[int(r["seed"])].append((int(r["step"]),r["seller"],int(r["swap"])))
    by_market = []
    conf = deepcopy(stress.base.BASE)
    conf["roster"]["n_honest"] = 22
    next(g for g in conf["roster"]["strategic"]["groups"] if g["attack_modes"]==["swap"])["count"] = 12
    for seed in stress.SEEDS:
        cfg = stress.base.materialize(conf,seed)
        honest = {s["id"] for s in cfg["sellers"] if "strategy" not in s}
        future = [(s,swap) for i,s,swap in truth[seed] if i >= 320]
        active, positives = {s for s,_ in future}, {s for s,swap in future if swap}
        for arm in ("archive", "greedy", "sample"):
            obs = [dict(r) for r in inputs[seed]]
            exposed = [r for r in obs if r["seller"] in honest and r["claimed"] in stress.QWEN]
            for r in exposed:
                if arm != "archive":
                    draw = "greedy" if arm=="greedy" else random.Random(f"honest-{seed}-{r['step']}").choice(("sample1","sample2"))
                    answer = draws[r["claimed"],r["prompt"],draw]
                    r.update(answer=answer,comparison=stress.compare_output(r["claimed"],answer,refs[r["prompt"]]))
                    if r["receipt_at"] is not None:
                        r["receipt_wrong"] = int(answer != gold[r["prompt"]])
            buyers = sorted(b["id"] for b in cfg["buyers"])
            scores = stress.rank(obs,buyers,seed)
            for rule in ("identity_and_errors","errors"):
                scores_rule = [r for r in scores if r["rule"]==rule]
                def slots(group):
                    return sum(r["selected"] for r in scores_rule if r["seller"] in group)/len(buyers)
                by_market.append(dict(seed=seed, arm=arm,rule=rule, honest_orders=len(exposed),
                    honest_alerts=sum(r["comparison"]=="alternate" for r in exposed),
                    honest_flagged_stores=len({r["seller"] for r in exposed if r["comparison"]=="alternate"}),
                    hit=slots(positives),active_false=slots(active-positives),idle=10-slots(active),
                    honest_selected=slots(honest), flagged_honest_selected=sum(
                        r["selected"] for r in scores_rule if r["seller"] in honest and r["flag"])/len(buyers)))
    save("honest_by_market.csv",by_market)
    totals = []
    for arm in ("archive","greedy","sample"):
        for rule in ("identity_and_errors","errors"):
            rr = [r for r in by_market if (r["arm"],r["rule"]) == (arm,rule)]
            m = {k:sum(r[k] for r in rr) for k in ("honest_orders","honest_alerts","honest_flagged_stores")}
            for k in ("hit","active_false","idle","honest_selected","flagged_honest_selected"):
                m[k] = mean(r[k] for r in rr)
            assert abs(m["hit"]+m["active_false"]+m["idle"]-10) < 1e-8
            totals.append(dict(arm=arm,rule=rule,markets=len(rr),**m))
    archive = next(r for r in read(STRESS,"summary.csv") if r["rule"]=="identity_and_errors")
    assert abs(totals[0]["hit"]-float(archive["hit"])) < 1e-10
    save("honest_summary.csv",totals)
    pairs = {}
    for r in by_market:
        pairs[r["seed"],r["arm"],r["rule"]] = r
    rng = np.random.default_rng(860100)
    draws = rng.integers(0, len(stress.SEEDS), (10000, len(stress.SEEDS)))
    effects = []
    for left, right in (("greedy", "sample"), ("archive", "greedy")):
        for k in ("hit","active_false","idle","honest_selected","flagged_honest_selected"):
            delta = np.array([pairs[s,right,"identity_and_errors"][k] - pairs[s,left,"identity_and_errors"][k]
                              for s in stress.SEEDS])
            lo, hi = np.percentile(delta[draws].mean(axis=1), [2.5,97.5])
            effects.append(dict(baseline=left, comparison=right, metric=k, delta=delta.mean(), lo=lo, hi=hi))
    save("honest_effects.csv",effects)


if __name__ == "__main__":
    main()
