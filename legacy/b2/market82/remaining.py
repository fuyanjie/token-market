"""Value the remaining public task mix using the concave envelope of each task type."""

from bisect import bisect_right
from .planning import Integrated, WEIGHTS
from .online import segments

WORKLOAD = ("remaining", "pooled", "remaining_one", "pooled_one")


class Value:
    """Continuous relaxation for the remaining orders at training-average prices."""

    def __init__(self, offers, counts):
        self.price = [0.0]
        self.score = [0.0]
        self.marginal = []
        for k, rate, width in sorted(offers, key=lambda row: -row[1]):
            money = width * counts[k]
            if money <= 0:
                continue
            self.marginal.append(rate)
            self.price.append(self.price[-1] + money)
            self.score.append(self.score[-1] + rate * money)
        self.marginal.append(0.0)

    def __call__(self, cash):
        if cash <= 0:
            return 0.0
        j = bisect_right(self.price, cash) - 1
        return self.score[j] + (cash - self.price[j]) * self.marginal[j]


class Workload(Integrated):
    def __init__(self, mode="remaining", weights=WEIGHTS):
        super().__init__("integrated", weights)
        self.track = mode.startswith("remaining")
        if mode.endswith("_one"):
            self.one = True
            self.rows_enabled = self.checks_enabled = False

    def start(self, v):
        if v["time"] == 0:
            arms = self.frame["arms"]
            total = sum(a[0]["n"] for a in arms.values())
            self.frequency = {k: a[0]["n"] / total for k, a in arms.items()}
            self.left = {k: round(v["remaining"] * p) for k, p in self.frequency.items()}
            self.offers = list(segments(arms, self.one, self.prior))
        if self.track:
            self.left[self.kind] -= 1
            counts = self.left
        else:
            counts = {k: (v["remaining"] - 1) * p for k, p in self.frequency.items()}
        self.curve = Value(self.offers, counts)
        return super().start(v)

    def loss(self, c):
        return self.curve(self.budget) - self.curve(self.budget - c)
