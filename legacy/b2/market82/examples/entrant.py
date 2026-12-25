"""A standalone price-sensitive buyer using empirical returns from training."""

import json
import sys
from collections import Counter
from math import prod

stop = {"stop": True}


def book(v, action, models):
    parts = v["options"].get(action)
    if not parts:
        return None
    if isinstance(models, str):
        models = [models] * len(parts)
    available = v["money"]
    used = Counter()
    chosen = []
    for lot, m in zip(parts, models, strict=True):

        def risk(o):
            return 1 - (o["flags"] + 1) / (o["scans"] + 6)

        offers = []
        for o in v["offers"]:
            if o["model"] != m or used[o["shop"]] >= o["free"]:
                continue
            held = lot["inputs"][m] * o["inp"] + lot["cap"] * o["out"]
            if held <= available:
                offers.append((held / risk(o), o["shop"], held, risk(o)))
        if not offers:
            return None
        _, shop, cost, chance = min(offers)
        available -= cost
        used[shop] += 1
        chosen.append((shop, chance))
    return (
        {"buy": action, "shops": [s for s, p in chosen]},
        v["money"] - available,
        prod(p for s, p in chosen),
    )


class Buyer:
    def __init__(self, policy):
        self.policy = policy
        self.plan = None

    def select(self, v):
        if v["history"]:
            if len(v["history"]) > 1 or not self.plan:
                return stop
            if self.plan["tail"] == "rule" and "rule" in v["choices"]:
                return {"submit": "rule"}
            follow = book(v, self.plan["tail"], self.plan["last"])
            return follow[0] if follow else stop
        self.plan = None
        task = v["task"]
        key = v["limits"] + ("-mixed" if "ll" in v["options"]["direct"][0]["inputs"] else "-qwen")
        if "given" in task:
            key = "given" if task["given"] else "raw"
        elif "suite" in task:
            key = task["suite"] + "-" + key
        elif v["time"] + v["remaining"] == 24:
            key = "core-" + key
        best = (0.0, 0.0)
        action = stop
        for plan in self.policy[key]["arms"][task["kind"]]:
            name = plan["op"]
            if name == "local":
                if name not in v["choices"]:
                    continue
                act, hold, chance = {"submit": "local"}, 0.0, 1.0
            else:
                offer = book(v, name, plan["models"])
                if not offer:
                    continue
                act, hold, chance = offer
            if plan["last"]:
                n, _, cap = plan["future"]
                future = [
                    o["inp"] * n + o["out"] * cap for o in v["offers"] if o["model"] == plan["last"]
                ]
                if not future or hold + min(future) > v["money"]:
                    continue
                hold += min(future)
                chance *= (5 / 6) ** (plan["nlegs"] - len(plan["models"]))
            score = chance * plan["mean"][1] - 0.1 * hold / max(1.0, v["money"] / v["remaining"])
            if (score, -hold) > best:
                best = (score, -hold)
                self.plan = plan
                action = act
        return action


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        agent = Buyer(json.load(f))
    for line in sys.stdin:
        print(json.dumps(agent.select(json.loads(line))), flush=True)
