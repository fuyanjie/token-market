"""Predict the opportunity cost of spending cash from joint within-task training quotes."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import ceil
from statistics import mean
from pathlib import Path

from .catalog import LEVEL
from .dataio import panel, read_deck, historical_training, DEFAULT
from .planning import Planner, GRID, PRIOR, WEIGHTS, load_weights
from .supply import medians


CHOICES = {
    "quote_one": ("one", "empirical"),
    "quote_pay": ("one", "payments"),
    "quote_hold": ("one", "holds"),
    "quote_adaptive_one": ("adaptive_one", "empirical"),
    "quote_retry": ("adaptive_retry", "empirical"),
    "quote_adaptive": ("adaptive", "empirical"),
}


def efficient(bids):
    """Discard a bid if another requires less cash up front, costs less and returns at least as much."""
    kept = []
    for hold, charge, gain in sorted(bids, key=lambda a: (a[0], a[1], -a[2])):
        if gain > 0 and not any(c <= charge and v >= gain for _, c, v in kept):
            kept.append((hold, charge, gain))
    return tuple(kept)


def curves(size, horizon, arrivals):
    """A time step sees one joint set of quotes, reserves the cap and carries forward the unspent cash."""
    counts = Counter(arrivals)
    n = sum(counts.values())
    rows = [[0.0] * size]
    for _ in range(horizon - 1):
        prev = rows[-1]
        row = [0.0] * size
        for bids, copies in counts.items():
            best = prev.copy()
            for hold, fee, u in bids:
                for b in range(hold, size):
                    offer = u + prev[b - fee]
                    if offer > best[b]:
                        best[b] = offer
            for b, v in enumerate(best):
                row[b] += v * copies
        rows.append([v / n for v in row])
    return rows


def roles(card, op):
    if op == "pair":
        return ("left", "right")
    if op == "fields":
        return ("shots", "fouls") if "shots" in card["first"] else ("attributesA", "attributesB")
    if op == "local":
        return ()
    return (op,)


def forecast_costs(cards, r, equal):
    """Keep the route's training mean. Vary only the input bill, which is visible before payment."""
    bins = []
    for card in cards:
        cost = 0.0
        output = 0.0
        for role, m in zip(roles(card, r["op"]), r["models"], strict=True):
            z = card["nodes"][card["first"][role]]
            p, q = medians()[LEVEL[m]]
            cost += p * z["inputs"][m]
            output += q * (z["equal"] if equal else 256)
        bins.append((cost, output))
    reserve_tail = 0.0
    if r["last"]:
        x, y, k = r["future"]
        reserve_tail = (k - y) * medians()[LEVEL[r["last"]]][1]
    mu = mean(c for c, _ in bins)
    for cost, output in bins:
        estimate = r["price"] + cost - mu
        required = max(cost + output, estimate + reserve_tail)
        yield required, estimate


def distribution(cards, frame, equal, single, mode):
    by = defaultdict(list)
    for card in cards:
        by[card["task"]["kind"]].append(card)
    for kind, cohort in by.items():
        bids = [[] for _ in cohort]
        for r in frame["arms"][kind]:
            if single and r["op"] in ("pair", "read", "fields"):
                continue
            gain = r["mean"][1] * PRIOR ** r["nlegs"]
            if gain <= 0:
                continue
            invoices = list(forecast_costs(cohort, r, equal))
            if mode == "holds":
                invoices = [(mean(i for i, _ in invoices), r["price"])] * len(invoices)
            for options, (hold, charge) in zip(bids, invoices, strict=True):
                fee = ceil(charge / GRID)
                required = fee if mode == "payments" else max(fee, ceil(hold / GRID))
                assert 0 <= fee <= required
                options.append((required, fee, gain))
        yield from map(efficient, bids)


@lru_cache(maxsize=32)
def plan(file, scope, initial, single, mode, training):
    frame = load_weights(file)[scope]
    if training is not None:
        cards = read_deck(training)
    elif scope in ("raw", "given"):
        cards = historical_training(DEFAULT.parent)[scope]
    else:
        prefix = scope.rsplit("-", 2)
        cards = panel(prefix[0] if len(prefix) == 3 else "main")
    assert len(cards) == frame["horizon"] * 6
    arrivals = distribution(cards, frame, "equal" in scope, single, mode)
    return curves(ceil(initial / GRID) + 1, frame["horizon"], arrivals)


class QuotePlanner(Planner):
    def __init__(self, method, weights=WEIGHTS, training=None):
        baseline, self.mode = CHOICES[method]
        super().__init__(baseline, weights)
        self.training = Path(training) if training is not None else None

    def continuation(self, key, money):
        return plan(self.weights, key, money, self.one, self.mode, self.training)
