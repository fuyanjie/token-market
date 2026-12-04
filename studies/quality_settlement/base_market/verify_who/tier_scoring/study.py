"""Paired comparison against both prior verification policies."""
import csv
import gzip
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import experiment

ARMS = ("random", "decision_value", "tier_decision_value")


def load_orders(path, policies):
    runs = {arm: {} for arm in policies}
    with gzip.open(path, "rt") as f:
        for r in csv.DictReader(f):
            if r["policy"] in runs:
                key = (int(r["seed"]), int(r["step"]))
                assert key not in runs[r["policy"]]
                runs[r["policy"]][key] = r
    return runs


def category(r, d):
    if r["filled"] != d["filled"]:
        return "single"
    if r["filled"] == "0":
        return "neither"
    return "same" if r["seller"] == d["seller"] else "switch"


def compare():
    prior = load_orders(HERE.parent / "orders.csv.gz", ARMS[:2])
    runs = load_orders(HERE / "orders.csv.gz", ARMS)
    assert all(runs[a] == prior[a] for a in prior), "Baseline order logs changed"
    keys = set(prior["random"])
    assert len(keys) == 9600 and all(set(rows) == keys for rows in runs.values())
    pairs = []
    for policy in ARMS[1:]:
        for seed in experiment.base.TEST:
            count = Counter()
            for i in range(480):
                ref, new = (runs[a][seed, i] for a in ("random", policy))
                assert all(ref[k] == new[k] for k in ("task", "buyer", "kind"))
                flow = category(ref, new)
                delta = int(new["clean"]) - int(ref["clean"])
                count[flow] += delta
                if flow == "switch":
                    count["gain"] += delta == 1
                    count["loss"] += delta == -1
                if flow == "single":
                    count["late_single" if i >= 240 else "early_single"] += delta
                    count["only_policy_clean"] += int(new["clean"])
                    count["only_random_clean"] += int(ref["clean"])
                old = runs["decision_value"][seed, i]
                if category(ref, old) == "switch" and int(old["clean"]) < int(ref["clean"]):
                    count["old_lost_now_clean"] += int(new["clean"])
            pairs.append(dict(policy=policy, seed=seed, **{k:count[k] for k in
                        "switch gain loss same single early_single late_single only_policy_clean only_random_clean old_lost_now_clean".split()}))
    experiment.write_csv("paired.csv", pairs, HERE)


if __name__ == "__main__":
    experiment.main(ARMS, HERE)
    compare()
