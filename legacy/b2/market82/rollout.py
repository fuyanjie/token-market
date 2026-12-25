"""Use a paired wallet intervention to decide whether to start a proposed decomposition."""

from collections import Counter, defaultdict
from functools import lru_cache
import json
from math import log1p
from pathlib import Path
from .planning import Planner, WEIGHTS
from .context import scale, ridge

NAMES = ("rollout", "rollout_current", "rollout_type", "rollout_all")
GATE = Path(__file__).parent / "data" / "rollout.json"
FEATURES = (
    "question",
    "numbers",
    "percentage",
    "rows",
    "direct_tokens",
    "relative_side",
    "quoted_value_change",
    "quote_change",
    "reliability_change",
    "legs",
    "time_left",
    "cash_per_arrival",
    "flag_rate",
    "visible_audits",
    "equal",
)


def observe(v, base, split):
    a, c, r = base.proposal
    b, d, q = split.proposal
    scans = sum(x["scans"] for x in v["offers"])
    flags = sum(x["flags"] for x in v["offers"])
    return list(split.x) + [
        b - a,
        d - c,
        q - r,
        split.selected["nlegs"],
        v["remaining"] / (v["time"] + v["remaining"]),
        log1p(v["money"] / v["remaining"]),
        flags / (1 + scans),
        log1p(scans),
        int(v["limits"] == "equal"),
    ]


def estimate(rows):
    """Each distinct training parent gets unit mass across its candidate states."""
    counts = Counter(r["parent"] for r in rows)
    weights = [1 / counts[r["parent"]] for r in rows]
    n = len(counts)

    def avg(values):
        return sum(w * x for w, x in zip(weights, values)) / n

    kinds = sorted({r["kind"] for r in rows})
    values = [r["x"] for r in rows]
    mu = [avg(x) for x in zip(*values)]
    sd = [avg((x - m) ** 2 for x in col) ** 0.5 for m, col in zip(mu, zip(*values))]
    # One indicator per task type, plus a common intercept.
    x = [[1.0] + [int(r["kind"] == k) for k in kinds] + scale(r["x"], (mu, sd)) for r in rows]
    output = dict(kinds=kinds, center=[mu, sd], parents=n, decisions=len(rows), features=FEATURES)
    factor = [(w * len(rows) / 6) ** 0.5 for w in weights]
    design = [[z * f for z in a] for a, f in zip(x, factor)]
    for target in ("wallet", "current"):
        output[target] = ridge(design, [f * r[target] for f, r in zip(factor, rows)])
    grouped = defaultdict(list)
    for r, w in zip(rows, weights):
        grouped[r["kind"]].append((r["wallet"], w))
    output["type"] = {k: sum(y * w for y, w in v) / sum(w for y, w in v) for k, v in grouped.items()}
    return output


def forecast(rule, method, kind, x):
    if method == "rollout_all":
        return 1.0
    if method == "rollout_type":
        return rule["type"].get(kind, 0.0)
    v = [1.0] + [int(kind == k) for k in rule["kinds"]] + scale(x, rule["center"])
    target = "current" if method == "rollout_current" else "wallet"
    return sum(a * b for a, b in zip(rule[target], v, strict=True))


@lru_cache
def load_gate(file):
    return json.loads(Path(file).read_text())


class Rollout:
    """Compare a direct order with optional recovery to a proposed split with an adaptive tail."""

    def __init__(self, method="rollout", weights=WEIGHTS, gate=GATE):
        if method not in NAMES:
            raise ValueError(method)
        self.method = method
        self.rule = None if method == "rollout_all" else load_gate(gate)
        self.base = Planner("adaptive_retry", weights)
        self.split = Planner("adaptive_decompose", weights)
        self.active = None
        self.proposals = {}

    def accept(self, v, x):
        kind = v["task"]["kind"]
        return forecast(self.rule, self.method, kind, x) > 0

    def select(self, v):
        if v["history"]:
            return self.active.select(v)
        a = self.base.select(v)
        b = self.split.select(v)
        self.active = self.base
        if b.get("buy") in ("pair", "read", "fields"):
            x = observe(v, self.base, self.split)
            accepted = self.accept(v, x)
            self.proposals[v["time"]] = (v["task"]["kind"], x, accepted)
            if accepted:
                self.active = self.split
                return b
        return a
