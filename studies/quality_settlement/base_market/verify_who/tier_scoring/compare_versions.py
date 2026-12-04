"""Read the completed three-arm log and match the two scoring versions."""
import csv
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import compare_orders as ledger

ARMS = ("random", "decision_value", "tier_decision_value")


def flow(left, right):
    if left["filled"] and right["filled"]:
        return "same" if left["seller"] == right["seller"] else "switch"
    if left["filled"]:
        return "left_only"
    return "right_only" if right["filled"] else "neither"


def main():
    cfg = ledger.load_config(str(ledger.SOURCE / "configs/v1.0/scale.yaml"))
    cfg["roster"]["resample_per_seed"] = True
    buyers = {b["id"]: b["jurisdiction"] for b in cfg["buyers"]}
    budgets = {b["id"]: b["budget"] * cfg["market"]["budget_multiplier"] for b in cfg["buyers"]}
    cal = json.loads((ledger.HERE.parent / "results/calibration.json").read_text())
    fees = (.05 * cal["u"], cfg["market"]["audit"]["cost"])
    logs = {arm: {} for arm in ARMS}
    with gzip.open(HERE / "orders.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            key = int(r["seed"]), int(r["step"])
            assert key not in logs[r["policy"]]
            logs[r["policy"]][key] = r
    keys = {(s, i) for s in range(720, 740) for i in range(480)}
    assert all(set(run) == keys for run in logs.values())
    with gzip.open(HERE / "old_vs_new_orders.csv.gz", "wt") as f:
        writer = None
        for seed in range(720, 740):
            roster = {s["id"]: s for s in ledger.materialize(cfg, seed)["sellers"]}
            difficulties = ledger.load_difficulties(seed)
            streams = [ledger.enrich(logs[a], seed, roster, buyers, budgets, fees, cal, difficulties) for a in ARMS]
            for i, (ref, old, new) in enumerate(zip(*streams)):
                records = [logs[a][seed, i] for a in ARMS]
                r = records[0]
                assert all(all(x[k] == r[k] for k in ("task","kind","buyer")) for x in records)
                pair = dict(seed=seed, step=i, task=r["task"], kind=r["kind"], difficulty=difficulties[r["task"]],
                            buyer=r["buyer"], direct=flow(old,new), random_old=flow(ref,old),
                            random_new=flow(ref,new), random_clean=ref["clean"])
                for prefix, order, record in zip(("old_","new_"), (old,new), records[1:]):
                    pair.update({prefix+k:v for k,v in order.items()})
                    pair.update({prefix+k:record[k] for k in ("audit","verify","selected","returned")})
                if writer is None:
                    writer = csv.DictWriter(f, pair)
                    writer.writeheader()
                writer.writerow(pair)


if __name__ == "__main__":
    main()
