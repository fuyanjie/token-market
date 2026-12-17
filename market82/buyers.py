"""Policies depend solely on the public view. Prices are in micro-yuan per token."""

from collections import Counter, defaultdict
from math import log, sqrt
from .catalog import LEVEL, TIERS

STOP = {"stop": True}


def quote(lot, offer):
    return lot["inputs"][offer["model"]] * offer["inp"] + lot["cap"] * offer["out"]


def reliability(offer):
    return 1 - (offer["flags"] + 1) / (offer["scans"] + 6)


def shop_index(v):
    by = defaultdict(list)
    for offer in v["offers"]:
        by[offer["model"]].append(offer)
    return by


def allocate(v, option, models=None, *, safe=False, index=None, assess=reliability):
    lots = v["options"].get(option)
    if not lots:
        return None
    if isinstance(models, str):
        models = [models] * len(lots)
    if models is not None and len(models) != len(lots):
        return None
    subset = option in ("items", "patch", "amend", "verify")
    result = [None] * len(lots)
    chosen = [None] * len(lots)
    left = v["money"]
    used = Counter()
    by = index if index is not None else shop_index(v)
    for j in sorted(range(len(lots)), key=lambda i: -max(lots[i]["inputs"].values())):
        lot = lots[j]
        choices = [models[j]] if models is not None else list(lot["inputs"])
        if choices == [None] and subset:
            continue
        best = ()
        selected = None
        for m in choices:
            if m not in lot["inputs"]:
                continue
            for o in by.get(m, ()):
                if used[o["shop"]] >= o["free"]:
                    continue
                hold = quote(lot, o)
                if hold > left + 1e-7:
                    continue
                rank = (hold / (max(0.1, assess(o)) if safe else 1), hold, o["shop"])
                if selected is None or rank < best:
                    best, selected = rank, o
        if selected is None:
            if subset:
                continue
            return None
        left -= best[1]
        used[selected["shop"]] += 1
        result[j] = selected["shop"]
        chosen[j] = selected
    if not any(result):
        return None
    return dict(buy=option, shops=result), chosen, v["money"] - left


def buy(v, action, models=None, **options):
    a = allocate(v, action, models, **options)
    return a[0] if a else STOP


def first(v):
    return "pair" if "pair" in v["options"] else "read" if "read" in v["options"] else "plan"


def close(v, model="q9", *, bulk=False, execute=False, safe=False):
    if execute and "rule" in v["choices"]:
        return dict(submit="rule")
    if "solve" in v["options"]:
        return buy(v, "solve", model, safe=safe)
    if "items" in v["options"]:
        return buy(v, "bulk" if bulk else "items", model, safe=safe)
    return STOP


class Fixed:
    def __init__(self, method):
        self.method = method

    def select(self, v):
        m = self.method
        if m.startswith("table_"):
            if v["history"]:
                return {"submit": "rule"} if "rule" in v["choices"] else STOP
            if v["task"]["kind"] == "tanq":
                return buy(v, m[6:], "q9")
            m = "plan_local"
        if m in ("plan_local", "event_review", "specialists"):
            if v["history"]:
                return STOP
            if "local" in v["choices"]:
                if m == "plan_local" or "events" not in v["options"]:
                    return {"submit": "local"}
                return buy(v, "fields" if m == "specialists" else "events", "q9")
            return buy(v, "plan", "q9")
        if v["history"]:
            if m in ("relay", "mixed_relay", "bulk", "execute"):
                return close(
                    v, "ds" if m == "mixed_relay" else "q9", bulk=m == "bulk", execute=m == "execute"
                )
            if m == "repair" and "patch" in v["options"]:
                return buy(v, "patch", "q9")
            if m == "cascade":
                r = v["receipts"][0]
                if needs_check(r) and "plan" in v["options"]:
                    return buy(v, "plan", "q9")
            return STOP
        if m == "cheap":
            return buy(v, "direct")
        if m in ("relay", "mixed_relay", "bulk", "execute"):
            return buy(v, first(v), "ge" if m == "mixed_relay" else "q4")
        if m == "repair":
            return buy(v, "direct", "q9")
        if m == "cascade":
            return buy(v, "direct", "q2")
        if m == "plan":
            return buy(v, "plan", "q9")
        if m == "same":
            return buy(v, "plan", "q4")
        if m == "skim":
            return buy(v, "skim" if "skim" in v["options"] else "direct", "q4")
        if m in LEVEL:
            return buy(v, "direct", m)
        raise ValueError(m)


PEERS = ("cheap", "mid", "high", "analyst", "screen", "chain")


class TierBuyer:
    """Keep demand by tariff class, while allowing any posted family at that class."""

    def __init__(self, method):
        self.method = method

    def select(self, v):
        def choose(name, level):
            subset = [s for s in v["offers"] if s["model"] in TIERS[level]]
            return buy({**v, "offers": subset}, name)

        m = self.method
        if not v["history"]:
            if m == "mid":
                return choose("direct", 2)
            if m == "high":
                return choose("direct", 3)
            if m == "analyst":
                return choose("plan", 3)
            if m == "screen":
                return choose("direct", 1)
            if m == "chain":
                return choose(first(v), 2)
        if m == "chain":
            if "rule" in v["choices"]:
                return {"submit": "rule"}
            if "solve" in v["options"]:
                return choose("solve", 3)
            if "items" in v["options"]:
                return choose("items", 3)
        if m == "screen" and "plan" in v["options"]:
            r = v["receipts"][0]
            if needs_check(r):
                return choose("plan", 3)
        return STOP


def needs_check(r):
    return (
        r["missing"]
        or not r.get("valid", True)
        or not r.get("option", True)
        or not r.get("quoted", True)
        or len(r.get("filled", range(6))) < 6
        or not r.get("pairs", 1)
    )


class Bandit:
    """A separate upper-confidence bound per observed task type and first-stage service."""

    def __init__(self):
        self.picked = {}
        self.n = Counter()
        self.s = Counter()

    def select(self, v):
        if v["history"]:
            if v["history"][0] in ("pair", "read"):
                return close(v, execute=True)
            return STOP
        for obs in v["feedback"]:
            key = self.picked[obs["time"]]
            self.n[key] += 1
            self.s[key] += obs["points"]
        index = shop_index(v)
        kind = v["task"]["kind"]
        plans = []
        for action, lots in v["options"].items():
            for model in lots[0]["inputs"]:
                alloc = allocate(v, action, model, index=index, safe=True)
                if not alloc:
                    continue
                act, offers, held = alloc
                key = (kind, action, model)
                mean = (1 + self.s[key]) / (2 + self.n[key])
                ucb = mean + sqrt(2 * log(2 + sum(self.n.values())) / (1 + self.n[key]))
                score = ucb - 0.12 * held / max(1, v["money"] / v["remaining"])
                plans.append((score, key, act))
        if not plans:
            return STOP
        best, key, act = max(plans, key=lambda p: (p[0], p[1]))
        self.picked[v["time"]] = key
        return act


BASIC = (
    "table_direct",
    "table_plan",
    "table_pair",
    "table_fields",
    "specialists",
    "event_review",
    "plan_local",
    "cheap",
    "q0",
    "q2",
    "q4",
    "q9",
    "ge",
    "ll",
    "m3",
    "gl",
    "ds",
    "os",
    "plan",
    "same",
    "skim",
    "cascade",
    "repair",
    "relay",
    "mixed_relay",
    "bulk",
    "execute",
    "ucb",
)


def buyer(method, **kwargs):
    if method.startswith("fit_"):
        from .calibrate import apply, FILE_PRIORS
        from .invoice import FILE

        _, source, base = method.split("_", 2)
        if base not in ("invoice_one", "invoice", "value_11") or source not in tuple("ABCDEH"):
            raise ValueError(method)
        model = kwargs.pop("calibration", FILE_PRIORS)
        return apply(buyer(base, **kwargs), source, model, kwargs.get("rates", FILE))
    if method.startswith("value_") or method in ("champion", "avoid", "affordable", "trainbest"):
        from .value import ValueBuyer, Simple

        if method.startswith("value_"):
            return ValueBuyer(method, **kwargs)
        return Simple(method, **kwargs)
    if method in ("jackknife_split", "jackknife_family"):
        from .paired import Jackknife

        return Jackknife(method, **kwargs)
    if method.startswith("quote_"):
        from .forecast import QuotePlanner

        return QuotePlanner(method, **kwargs)
    if method == "ucb":
        return Bandit()
    if method.startswith(("bundle_same_", "bundle_apart_", "bundle_single_")):
        from .batch import GroupBuyer

        return GroupBuyer(method, **kwargs)
    if method in PEERS[1:]:
        return TierBuyer(method)
    if method in BASIC:
        return Fixed(method)
    if method.startswith("rollout"):
        from .rollout import Rollout

        return Rollout(method, **kwargs)
    if method.startswith("invoice"):
        from .invoice import InvoiceBuyer

        return InvoiceBuyer(method, **kwargs)
    from .remaining import Workload, WORKLOAD

    if method in WORKLOAD:
        return Workload(method, **kwargs)
    from .recourse import Recourse, NAMES

    if method in NAMES:
        return Recourse(method, **kwargs)
    from .rows import ROW_BUYERS, RowBuyer

    if method in ROW_BUYERS:
        return RowBuyer(method, **kwargs)
    from .checks import Verify, CHECKS

    if method in CHECKS:
        return Verify(method, **kwargs)
    from .routers import Router, ROUTERS

    if method in ROUTERS:
        return Router(method, **kwargs)
    from .transfer import NewService, UNSEEN

    if method in UNSEEN:
        return NewService(method, **kwargs)
    from .pacing import Pacing, BUYERS

    if method in BUYERS:
        return Pacing(method, **kwargs)
    from .planning import Planner, Integrated

    if method in ("integrated", "with_rows", "with_checks"):
        return Integrated(method, **kwargs)
    return Planner(method, **kwargs)
