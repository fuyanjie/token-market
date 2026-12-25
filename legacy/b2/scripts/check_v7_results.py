"""Verify public v7 metrics against the order-level exports, using only the standard library."""
import csv
from collections import defaultdict
from math import isclose
from pathlib import Path

RESULTS = Path(__file__).resolve().parents[1] / "results"


def records(path):
    with path.open(encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def verify_audit():
    blocks = defaultdict(lambda: defaultdict(list))
    for row in records(RESULTS / "v6/t4/order_probabilities.csv"):
        if row["method"] == "pilot" and row["arm"] == "B":
            blocks[row["seed"]][row["block"]].append(row)
    for row in records(RESULTS / "v7/audit_replay.csv"):
        epsilon = float(row["random_share"])
        eligible = [batch for batch in blocks[row["seed"]].values() if len(batch) == 10]
        hits = reachable = 0
        for batch in eligible:
            for order in batch:
                p = (1 - epsilon) * float(order["pick_probability"]) + epsilon / 10
                hits += p * int(order["attack"])
                reachable += p > 0
        assert len(eligible) == int(row["slots"])
        assert isclose(10 * hits / len(eligible), float(row["hits_per10"]), abs_tol=1e-12)
        assert isclose(reachable / (10 * len(eligible)), float(row["coverage"]))


def verify_quality():
    groups = defaultdict(list)
    for row in records(RESULTS / "v7/base_orders.csv"):
        groups[row["seed"]].append(row)
    for row in records(RESULTS / "v7/quality_checks.csv"):
        orders = groups[row["seed"]]
        assert len(orders) == int(row["served"])
        for field, metric in (("correct", "correct"), ("clean", "clean"), ("label", "revealed")):
            assert sum(int(order[field]) for order in orders) == int(row[metric])


if __name__ == "__main__":
    verify_audit()
    verify_quality()
    print("Verified v7 audit and quality tables.")
