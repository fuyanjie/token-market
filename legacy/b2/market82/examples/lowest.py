"""Minimal standalone submission. No project imports."""

import json
import sys


def select(v):
    if v["history"]:
        return {"stop": True}
    lot = v["options"]["direct"][0]
    quotes = []
    for o in v["offers"]:
        if o["model"] in lot["inputs"]:
            bound = o["inp"] * lot["inputs"][o["model"]] + o["out"] * lot["cap"]
            quotes.append((bound, o["shop"]))
    if not quotes or min(quotes)[0] > v["money"] + 1e-7:
        return {"stop": True}
    return {"buy": "direct", "shops": [min(quotes)[1]]}


if __name__ == "__main__":
    for s in sys.stdin:
        print(json.dumps(select(json.loads(s))), flush=True)
