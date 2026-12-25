"""Paired procurement under task-dependent loss and deadline acceptance."""
import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run_t5_eval as tm
from tokenmarket.purpose import utility

OUT = ROOT / "results/buyer_purpose"
BASE = tm.load_config(str(ROOT / "configs/buyer/purpose.yaml"))


def run(seed, mode, deadline):
    cfg = tm._t5_cfg(BASE, .2, seed)
    cfg["market"].update(quality_disclosure="rate_count", paired_disclosure_schedule=True)
    cfg["market"]["feedback"].update(mode="delayed_sparse", delay_L=1, rule="uniform")
    cfg["buyer_purpose"].update(mode=mode, deadline_ms=deadline)
    pool, cache, stats = tm._get_prepared(cfg, str(ROOT/"cache/llm_outputs.jsonl"))
    backends = tm.build_backends(cfg, {"mock","local_hf"}, cache)
    log = tm._MemLog()
    tm.run_single(cfg, "posted_price", "t5_recommender_compliant", seed, backends,
                  tm.Reputation(cfg["models"], stats), log, pool)
    return log.records


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    deadline = median(r["latency_ms"] for s in range(500,505) for r in run(s,None,0) if r["status"]=="allowed")
    (OUT/"protocol.json").write_text(json.dumps(dict(deadline_ms=deadline, calibration=[500,504],
        evaluation=[520,539],parameters=BASE["buyer_purpose"]), indent=2))
    values = {b["id"]:b["value_per_correct"] for b in BASE["buyers"]}
    totals = {}
    markets = []
    with gzip.open(OUT/"orders.csv.gz","wt") as f:
        w = None
        for seed in range(520,540):
            baseline = run(seed,None,deadline)
            ref = {}
            for mode in ("mandatory","optional","loss","acceptance"):
                rows = run(seed,mode,deadline)
                assert len(rows)==len(baseline)==480
                m = Counter()
                for r,b in zip(rows,baseline):
                    assert (r["task_id"],r["buyer_id"]) == (b["task_id"],b["buyer_id"])
                    if mode=="mandatory":
                        for key in ("seller_id","status","actual_cost","correct","attack_mode"):
                            assert r[key]==b[key]
                    filled = r["status"]=="allowed"
                    high, a = r["high_stakes"], r["accepted_on_time"]
                    c = int(bool(r["correct"]))
                    bill = r["actual_cost"]+r["audit_cost"]
                    v = values[r["buyer_id"]]
                    reason = r["rule_id"]
                    metrics = dict(requests=1,filled=int(filled),declined=int(reason=="BUYER-DECLINED"),
                        budget=int(reason=="MKT-BUDGET-EXHAUSTED"),other=int(not filled and reason not in
                        ("MKT-BUDGET-EXHAUSTED","BUYER-DECLINED")),high_wrong=int(high and filled and not c),
                        high_filled=int(high and filled),accepted=int(a),accepted_wrong=int(a and not c),
                        clean=int(c and r["attack_mode"]=="none"),paid=bill)
                    for objective in ("loss","acceptance"):
                        metrics[objective+"_utility"] = (utility(objective,v,high,c,a,bill,BASE["buyer_purpose"])
                            if filled else -v*BASE["buyer_purpose"]["fallback_time_cost_share"])
                    if mode=="mandatory":
                        ref[r["task_id"]]=r["seller_id"]
                    metrics["switched"] = int(filled and ref[r["task_id"]] is not None and r["seller_id"]!=ref[r["task_id"]])
                    m.update(metrics)
                    row=dict(seed=seed,mode=mode,task=r["task_id"],buyer=r["buyer_id"],seller=r["seller_id"],
                             high=int(high),reason=reason,**metrics)
                    if w is None:
                        w=csv.DictWriter(f,row); w.writeheader()
                    w.writerow(row)
                markets.append(dict(seed=seed,mode=mode,**m))
                totals.setdefault(mode,Counter()).update(m)
    for path, data in (("markets",markets),("summary",[dict(mode=k,**v) for k,v in totals.items()])):
        with (OUT/(path+".csv")).open("w") as f:
            w=csv.DictWriter(f,data[0]); w.writeheader(); w.writerows(data)
    print((OUT/"summary.csv").read_text())


if __name__=="__main__":
    main()
