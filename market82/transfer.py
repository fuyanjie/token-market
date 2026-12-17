"""Single-order procurement when only the incumbent family has training history."""

from collections import Counter
from .planning import Planner, WEIGHTS
from .catalog import LEVEL, TIERS

UNSEEN = {
    name + "_" + suffix: (name, suffix == "feedback")
    for name in ("one", "adaptive_one")
    for suffix in ("offer", "feedback")
}


class NewService(Planner):
    def __init__(self, name, weights=WEIGHTS):
        base, self.learn = UNSEEN[name]
        super().__init__(base + "_incumbent", weights)
        self.pending = {}
        self.residual = Counter()
        self.counts = Counter()

    def proxy(self, model):
        return TIERS[LEVEL[model]][0]

    def candidates(self):
        for route in super().candidates():
            if route["op"] in ("read", "pair", "fields"):
                continue
            yield route
            if route["op"] == "local":
                continue
            m = route["models"][0]
            for entrant in TIERS[LEVEL[m]][1:]:
                if self.by.get(entrant):
                    yield dict(route, models=[entrant])

    def predict(self, r, conditional=None):
        q = super().predict(r, conditional)
        if self.learn and r["op"] != "local":
            m = r["models"][0]
            q += self.residual[m] / (6 + self.counts[m])
        return min(1.0, max(0.0, q))

    def start(self, v):
        for report in v["feedback"]:
            key = report["time"]
            if key in self.pending:
                model, prior = self.pending.pop(key)
                self.residual[model] += report["points"] - prior
                self.counts[model] += 1
        action = super().start(v)
        if self.learn and self.selected:
            model = self.selected["models"][0]
            if model != self.proxy(model):
                self.pending[v["time"]] = (model, super().predict(self.selected))
        return action
