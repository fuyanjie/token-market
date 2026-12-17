"""Discrete shadow price and a pooled linear confidence model for delayed task feedback."""

from math import sqrt
from .catalog import LEVEL


def segments(arms, single, prior):
    # Upper concave hull for each task type. Only its marginal increments compete for funds.
    for kind, routes in arms.items():
        points = {0.0: 0.0}
        for r in routes:
            if single and r["op"] in ("read", "pair", "fields"):
                continue
            cost = r["price"]
            points[cost] = max(points.get(cost, 0.0), prior ** r["nlegs"] * r["mean"][1])
        front = []
        for x, y in sorted(points.items()):
            if front and y <= front[-1][1]:
                continue
            while len(front) > 1:
                a, b = front[-2]
                c, d = front[-1]
                if (d - b) * (x - c) > (y - d) * (c - a):
                    break
                front.pop()
            front.append((x, y))
        for (a, b), (c, d) in zip(front, front[1:]):
            yield kind, (d - b) / (c - a), c - a


def price(arms, target, single, prior):
    slopes = []
    total = sum(routes[0]["n"] for routes in arms.values())
    for k, rate, width in segments(arms, single, prior):
        slopes.append((rate, arms[k][0]["n"] / total * width))
    for lam, amount in sorted(slopes, reverse=True):
        if target < amount:
            return lam
        target -= amount
    return 0.0


def dot(u, v):
    return sum(a * b for a, b in zip(u, v))


class Linear:
    """One linear model per wallet, initialized at the training mean."""

    def __init__(self):
        self.inverse = [[float(i == j) for i in range(9)] for j in range(9)]
        self.coef = [0.0] * 9
        self.pending = {}

    def update(self, feedback):
        for r in feedback:
            x, prior = self.pending.pop(r["time"])
            v = [dot(z, x) for z in self.inverse]
            den = 1.0 + dot(v, x)
            delta = (r["points"] - prior - dot(self.coef, x)) / den
            for j, w in enumerate(v):
                self.coef[j] += w * delta
                for k, u in enumerate(v):
                    self.inverse[j][k] -= w * u / den

    def predict(self, route, prior, task, fee, chance):
        final = route["last"] or route["models"][-1]
        x = [
            1.0,
            prior,
            min(1.0, task["words"] / 50),
            float(task["percentage"]),
            float(route["op"] == "plan"),
            float(route["op"] in ("pair", "read")),
            LEVEL[final] / 3,
            min(fee / 800, 2.0),
            1 - chance,
        ]
        radius = sqrt(max(0.0, dot(x, [dot(z, x) for z in self.inverse])))
        return min(1.0, max(0.0, prior + dot(self.coef, x) + 0.10 * radius)), (x, prior)
