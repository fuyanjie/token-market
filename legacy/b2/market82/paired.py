"""Select an optional procurement plan using paired leave-one-task-out variation."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import sqrt

from .context import center, from_card, from_view, ridge, scale
from .dataio import DEFAULT, read_deck
from .fit import options
from .planning import Planner, WEIGHTS

NAMES = ("jackknife_split", "jackknife_family")


@lru_cache(maxsize=2)
def customers(path):
    by_type = defaultdict(list)
    for card in read_deck(path):
        by_type[card["task"]["kind"]].append(card)
    return by_type


@lru_cache(maxsize=32)
def history(path, kind, limits):
    cards = customers(path)[kind]
    mixed = "ll" in cards[0]["nodes"][cards[0]["first"]["direct"]]["shown"]
    y = defaultdict(list)
    for card in cards:
        for head, tail, _, _, result, _, _ in options(card, limits, mixed):
            y[head + tail].append(result["points"])
        y["stop"].append(0.0)
        if "local" in card:
            y["local"].append(card["local"]["points"])
    raw = [from_card(c) for c in cards]
    folds = []
    for i in range(len(cards)):
        units = raw[:i] + raw[i + 1 :]
        norm = center(units)
        folds.append((norm, [scale(f, norm) for f in units]))
    return y, folds


@lru_cache(maxsize=1024)
def leave_out(path, kind, limits, key):
    y, folds = history(path, kind, limits)
    scores = y[key]
    if len(scores) != len(folds):
        raise ValueError(f"Missing training route {kind} {key}")
    coefficients = []
    for i, (norm, x) in enumerate(folds):
        obs = scores[:i] + scores[i + 1 :]
        mean = sum(obs) / len(obs)
        coefficients.append((norm, mean, ridge(x, [s - mean for s in obs])))
    return coefficients


def description(policy, action):
    r = policy.selected
    if r is None:
        return "local" if action.get("submit") == "local" else "stop"
    return r["op"], tuple(r["models"]), r["tail"], r["last"]


@lru_cache(maxsize=32768)
def fitted_values(path, kind, limits, key, x):
    return tuple(
        min(1.0, max(0.0, mu + sum(a * b for a, b in zip(coef, scale(x, norm)))))
        for norm, mu, coef in leave_out(path, kind, limits, key)
    )


def dispersion(a, b, paired=True):
    def variance(obs):
        n = len(obs)
        mean = sum(obs) / n
        return (n - 1) / n * sum((v - mean) ** 2 for v in obs)

    return sqrt(
        variance([u - v for u, v in zip(a, b, strict=True)]) if paired else variance(a) + variance(b)
    )


class Jackknife:
    """Keep the original plan unless its alternative clears a penalty for fitted quality variation."""

    def __init__(
        self, method="jackknife_split", weights=WEIGHTS, training=None, *, penalty=1.0, paired=True
    ):
        if method not in NAMES:
            raise ValueError(method)
        self.family = method == "jackknife_family"
        self.base = Planner("adaptive_incumbent" if self.family else "adaptive_retry", weights)
        self.alt = Planner("adaptive" if self.family else "adaptive_decompose", weights)
        self.training = training
        self.penalty = penalty
        self.paired = paired
        self.stats = Counter()
        self.active = self.base

    def select(self, v):
        if v["history"]:
            return self.active.select(v)
        if "given" in v["task"]:
            raise ValueError("The paired rules use the new task panels.")
        a, b = self.base.select(v), self.alt.select(v)
        self.active = self.base
        if not self.family and b.get("buy") not in ("pair", "read", "fields"):
            return a
        k0 = description(self.base, a)
        k1 = description(self.alt, b)
        if k0 == k1:
            return a
        self.stats["offered"] += 1
        m0, c0, h0 = self.base.proposal
        m1, c1, h1 = self.alt.proposal
        # Value both cash outflows with the same continuation, even when the menus differ.
        gain = m1 + self.alt.loss(c1) - self.base.loss(c1) - m0
        if gain <= 0:
            return a
        self.stats["positive"] += 1
        if self.penalty:
            path = self.training or DEFAULT.parent / (v["task"].get("suite", "train") + ".jsonl.gz")
            x = tuple(from_view(v))
            kind = v["task"]["kind"]

            def returns(key, h):
                return [h * s for s in fitted_values(path, kind, v["limits"], key, x)]

            error = dispersion(returns(k0, h0), returns(k1, h1), self.paired)
            if gain <= self.penalty * error:
                return a
        self.stats["accepted"] += 1
        self.active = self.alt
        return b
