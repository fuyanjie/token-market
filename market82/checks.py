"""Paid verification of draft entries with paired correction and corruption labels."""

from collections import defaultdict
from statistics import mean
from .buyers import STOP
from .review import basket
from .planning import Planner, WEIGHTS

CHECKS = {
    f"verify{size}_{mode}": ("q" + size, mode)
    for size in ("4", "9")
    for mode in ("one", "all", "missing", "value", "neutral")
}


def learn(cards, mixed):
    returns = defaultdict(list)
    quality = defaultdict(list)
    for c in cards:
        if c["task"]["kind"] != "fan":
            continue
        root = c["nodes"][c["first"]["direct"]]
        for service in root["shown"]:
            if not mixed and not service.startswith("q"):
                continue
            paid = root["records"][service]["256"]
            indices = c["edges"]["verify/open:" + str(paid["verify"])]["next"]
            old = paid["score"]
            quality[service].append(old["points"])
            for idx in indices.values():
                node = c["nodes"][idx]
                for m in node["shown"]:
                    if not mixed and not m.startswith("q"):
                        continue
                    correction = node["records"][m]["256"]["score"]["delta"]
                    added = 2 * correction / (old["expected"] + old["offered"])
                    for key in (service + "/" + m, service + "/" + m + "/" + node["draft"]):
                        returns[key].append(added)
    fitted = {}
    for key, values in returns.items():
        parent = returns[key.rsplit("/", 1)[0]] if key.count("/") == 2 else values
        fitted[key] = (sum(values) + 6 * mean(parent)) / (len(values) + 6)
    return dict(u={m: mean(v) for m, v in quality.items()}, gain=fitted)


class Verify(Planner):
    """The first answer is held fixed across stopping and review policies."""

    def __init__(self, mode, weights=WEIGHTS):
        self.model, self.rule = CHECKS[mode]
        super().__init__("one", weights)

    def start(self, v):
        if self.kind != "fan" or not self.frame.get("checks"):
            return super().start(v)
        offer = self.assign(v, "direct", self.model)
        if not offer:
            return STOP
        self.first_risk = offer[2]
        return offer[0]

    def again(self, v):
        if self.rule == "one" or "verify" not in v["options"]:
            return STOP
        lots = v["options"]["verify"]
        if self.rule in ("all", "missing"):
            models = ["q9" if self.rule == "all" or lot["draft"] == "missing" else None for lot in lots]
            picked = self.assign(v, "verify", models)
            return picked[0] if picked else STOP
        return revisions(self, v, self.rule)[-1]


def revisions(buyer, v, rule):
    fit = buyer.frame["checks"]
    model = v["receipts"][0]["model"]
    retained = fit["u"][model]
    gains = []
    for lot in v["options"]["verify"]:
        delta = {}
        for m in lot["inputs"]:
            key = model + "/" + m
            delta[m] = fit["gain"].get(key + "/" + lot["draft"], fit["gain"].get(key, 0.0))
        gains.append(delta)
    return basket(buyer, v, "verify", retained, gains, neutral=rule == "neutral")
