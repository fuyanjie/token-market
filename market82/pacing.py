"""Buyers that set their own spending envelope using current, accrued or total funds."""

from .planning import Planner, Integrated, WEIGHTS

CONTROLLERS = {
    "one": "adaptive_one",
    "split": "adaptive_decompose",
    "repair": "adaptive_retry",
    "all": "adaptive",
    "integrated": "integrated",
}
RELEASE = ("isolated", "carry", "unpaced")
BUYERS = {r + "_" + k: (r, v) for r in RELEASE for k, v in CONTROLLERS.items()}


class Pacing:
    """Keep the same quality estimates, but use a simple spending rule instead of future value."""

    def __init__(self, method, weights=WEIGHTS):
        self.mode, base = BUYERS[method]
        self.plan = (Integrated if base == "integrated" else Planner)(base, weights)
        self.plan.ignore_cost = True

    def select(self, v):
        if self.mode == "unpaced":
            return self.plan.select(v)
        allotment = v["initial"] / (v["time"] + v["remaining"])
        if self.mode == "isolated":
            usable = allotment - sum(r["paid"] for r in v["receipts"])
        else:
            usable = v["money"] - allotment * (v["remaining"] - 1)
        return self.plan.select(dict(v, money=max(0.0, min(v["money"], usable))))
