"""Price-history buyer. Reads public JSON lines and a training catalogue, using the standard library."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


def infer_ratio(prices):
    """Most frequent within-zone, within-tier price ratio over the two traded grades."""
    ratios = Counter(
        round(p / q, 6)
        for k, levels in prices.items()
        if k.endswith(("_2", "_3"))
        for p in levels
        for q in levels
        if p < q
    )
    return min(ratios, key=lambda r: (-ratios[r], r))


def decide(observation, prices, two, ratio):
    stop = {"name": "stop", "shops": []}
    previous = observation["receipts"]
    if previous:
        if previous[0]["role"] != "root2":
            return stop
        order = "finish3"
    elif observation["dataset"] == "fin":
        order = "table3"
    else:
        order = "root2" if two else "self2"
    lot = next((row for row in observation["lots"] if row["name"] == order), None)
    if lot is None:
        return stop
    n = lot["lengths"][0]
    ready = []
    for seller in observation["offers"]:
        if seller["level"] != lot["level"] or not seller["free"]:
            continue
        reservation = n * seller["inp"] + lot["cap"] * seller["out"]
        if reservation > observation["money"] + 1e-8:
            continue
        group = seller["zone"] + "_" + str(seller["level"])
        discounted = round(seller["inp"] / ratio, 7) in prices.get(group, ())
        risk = min(0.9, (seller["flags"] + 0.25) / (seller["seen"] + 5.0))
        cost = n * seller["inp"] + 8 * seller["out"]
        ready.append((discounted, cost * (1 + 2 * risk), seller["shop"]))
    if not ready:
        return stop
    return {"name": order, "shops": [min(ready)[2]]}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("prices", type=Path)
    p.add_argument("--split", action="store_true")
    a = p.parse_args()
    prices = json.loads(a.prices.read_text())
    ratio = infer_ratio(prices)
    for line in sys.stdin:
        print(json.dumps(decide(json.loads(line), prices, a.split, ratio)), flush=True)
