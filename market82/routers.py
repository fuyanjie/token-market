"""Numerical adaptations of weighted preference routing and selective escalation."""

from math import exp, log
from .buyers import STOP, needs_check
from .context import from_view, scale
from .planning import Planner, WEIGHTS

ROUTERS = (
    "pair_one",
    "pair_plan",
    "pair_rank",
    "pair_value",
    "pair_sw",
    "pair_sw_value",
    "rescue",
    "rescue_net",
    "draft_both",
)
STRUCTURE = ("pair", "read", "fields")


def receipt(task, signal, types):
    """Six observable fields. The type is one-hot encoded."""
    return [
        task["words"],
        task["numbers"],
        signal["chars"],
        signal["numbers"],
        int(needs_check(signal)),
    ] + [int(task["kind"] == k) for k in types]


def sigmoid(z):
    return 1 / (1 + exp(-z))


def thresholds(X):
    options = []
    for j, col in enumerate(zip(*X)):
        order = sorted(range(len(col)), key=col.__getitem__)
        indices = [i for i in range(8, len(order) - 7) if col[order[i]] > col[order[i - 1]]]
        if indices:
            options.append((j, order, {i: (col[order[i - 1]] + col[order[i]]) / 2 for i in indices}))
    return options


def learn_head(X, y, choices):
    """Newton boosting on binary or fractional targets, with a unit leaf penalty."""
    mu = (sum(y) + 0.5) / (len(y) + 1)
    base = log(mu / (1 - mu))
    f = [base] * len(y)
    steps = []
    for _ in range(36):
        p = list(map(sigmoid, f))
        g = [t - u for t, u in zip(y, p)]
        h = [u * (1 - u) for u in p]
        total = sum(g)
        curvature = sum(h)
        best = total**2 / (curvature + 1)
        selected = None
        for j, order, by in choices:
            mass = var = 0.0
            for i, k in enumerate(order, 1):
                mass += g[k]
                var += h[k]
                if i not in by:
                    continue
                a = mass / (1 + var)
                b = (total - mass) / (1 + curvature - var)
                gain = a * mass + b * (total - mass)
                if gain > best:
                    best = gain
                    selected = (j, by[i], 0.12 * a, 0.12 * b)
        if selected is None:
            break
        steps.append(selected)
        j, t, a, b = selected
        for i, x in enumerate(X):
            f[i] += a if x[j] <= t else b
    return base, steps


def forecast(head, x):
    base, steps = head
    return sigmoid(base + sum(a if x[j] <= t else b for j, t, a, b in steps))


def escalation(cards):
    kinds = sorted({c["task"]["kind"] for c in cards})
    X = []
    old = []
    next_ = []
    for c in cards:
        draft = c["nodes"][c["first"]["direct"]]["records"]["q4"]["256"]
        final = c["nodes"][c["first"]["plan"]]["records"]["q9"]["256"]
        X.append(receipt(c["task"], draft["signal"], kinds))
        old.append(draft["score"]["points"])
        next_.append(final["score"]["points"])
    choices = thresholds(X)
    better = [int(b > a) for a, b in zip(old, next_)]
    return dict(
        types=kinds,
        upgrade=learn_head(X, better, choices),
        draft=learn_head(X, old, choices),
        final=learn_head(X, next_, choices),
    )


def training_pairs(arms, design, observations):
    out = {}
    for k, rows in arms.items():

        def best(flag):
            subset = [r for r in rows if r["op"] != "local" and (r["op"] in STRUCTURE) == flag]
            return max(subset, key=lambda r: (r["mean"][1], r["mean"][0], -r["price"]))

        a = best(False)
        b = best(True) if any(r["op"] in STRUCTURE for r in rows) else a

        def values(r):
            data = observations[k, (r["op"], tuple(r["models"])), (r["tail"], r["last"])]
            return [sample[2] for sample in data]

        out[k] = dict(x=design[k], single=rows.index(a), multi=rows.index(b), u=values(a), v=values(b))
    return out


def local_preference(pair, x=None, similarity=None):
    """Two-way win probability with ties split equally, and two mean returns."""
    if similarity is not None:
        top = max(similarity)
        w = [10 ** (value / top) for value in similarity] if top > 0 else [1.0] * len(similarity)
    else:
        w = [exp(-sum((a - b) ** 2 for a, b in zip(row, x)) / 4) for row in pair["x"]]

    def avg(v):
        return sum(a * b for a, b in zip(w, v, strict=True)) / sum(w)

    u = pair["u"]
    v = pair["v"]
    return avg([1.0 if b > a else 0.5 if a == b else 0.0 for a, b in zip(u, v)]), avg(u), avg(v)


class Router(Planner):
    def __init__(self, mode, weights=WEIGHTS):
        self.mode = mode
        super().__init__("one" if mode == "pair_one" else "fixed_tail", weights)

    def candidates(self):
        if not self.mode.startswith("pair"):
            return super().candidates()
        pair = self.frame["pairs"][self.kind]
        choices = super().candidates()
        indices = [pair["single"]]
        if self.mode != "pair_one":
            indices.append(pair["multi"])
        if self.mode in ("pair_rank", "pair_sw"):
            indices = [indices[int(self.probability > 0.5)]]
        return [r for i, r in enumerate(choices) if i in indices or r["op"] == "local"]

    def predict(self, r, conditional=None):
        if self.mode in ("pair_value", "pair_sw_value") and r["op"] != "local" and not self.selected_tail:
            return self.pair_values[int(r["op"] in STRUCTURE)]
        return super().predict(r, conditional)

    def start(self, v):
        if self.mode.startswith("pair"):
            self.selected_tail = False
            pair = self.frame["pairs"][self.kind]
            if self.mode.startswith("pair_sw"):
                p, a, b = local_preference(pair, similarity=v["task"]["similarity"])
            else:
                p, a, b = local_preference(pair, scale(from_view(v), self.frame["context"][self.kind]))
            self.probability = p
            self.pair_values = a, b
            return super().start(v)
        first = self.assign(v, "direct", "q4")
        if not first:
            return STOP
        self.first_risk = first[2]
        return first[0]

    def again(self, v):
        if self.mode.startswith("pair"):
            self.selected_tail = True
            return super().again(v)
        if "plan" not in v["options"]:
            return STOP
        next_order = self.assign(v, "plan", "q9")
        if not next_order:
            return STOP
        act, price, chance, _ = next_order
        if self.mode == "draft_both":
            return act
        est = self.frame["escalate"]
        x = receipt(v["task"], v["receipts"][0], est["types"])
        if self.mode == "rescue":
            return act if forecast(est["upgrade"], x) > 0.20 else STOP
        diff = chance * forecast(est["final"], x) - forecast(est["draft"], x)
        return act if self.first_risk * diff > self.loss(price) else STOP
