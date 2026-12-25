"""A finite-wallet baseline using training deliveries and a posterior over observed audits."""

from functools import lru_cache
from math import ceil, prod
import json
from pathlib import Path
from .buyers import STOP, allocate, shop_index, reliability
from .fit import condition
from .catalog import LEVEL, TIERS
from .context import status, scale, from_view
from .online import Linear, price

WEIGHTS = Path(__file__).parent / "data" / "policy.json"
GRID = 25
PRIOR = 5 / 6
REPLACEMENTS = ("retry_unconditional", "retry_syntax", "retry_conditional")
REMEDIES = (*REPLACEMENTS, "patch_only")
CONTEXT = (
    *REMEDIES,
    "adaptive",
    "adaptive_one",
    "adaptive_fixed",
    "adaptive_decompose",
    "adaptive_retry",
    "adaptive_blind",
    "adaptive_myopic",
    "adaptive_neutral",
)
STRATEGIES = CONTEXT + (
    "shadow",
    "shadow_one",
    "linucb",
    "dp",
    "one",
    "myopic",
    "one_myopic",
    "neutral",
    "one_neutral",
    "blind",
    "fixed_tail",
    "no_patch",
    "strict",
    "strict_one",
)

TRANSFER = {
    base + "_" + mode: (base, mode)
    for base in ("dp", "one", "adaptive", "adaptive_one")
    for mode in ("incumbent", "tier")
}


def single(method):
    return method in (
        *REMEDIES,
        "one",
        "one_myopic",
        "one_neutral",
        "strict_one",
        "adaptive_one",
        "adaptive_retry",
        "shadow_one",
    )


@lru_cache
def load_weights(path):
    return json.loads(Path(path).read_text())


def frontier(arms, is_single, prior, obj):
    best = {}
    for route in arms:
        if is_single and route["op"] in ("read", "pair", "fields"):
            continue
        cost = ceil(route["price"] / GRID)
        value = route["mean"][obj] * prior ** route["nlegs"]
        best[cost] = max(best.get(cost, 0), value)
    top = 0.0
    for cost, value in sorted(best.items()):
        if value > top:
            yield cost, value
            top = value


@lru_cache(maxsize=36)
def reserve(file, scope, limit, is_single, prior, obj):
    """Value of the next h tasks under the training mix and mean service prices."""
    arms = load_weights(file)[scope]["arms"]
    hist = [
        (choices[0]["n"], list(frontier(choices, is_single, prior, obj))) for choices in arms.values()
    ]
    total = sum(n for n, _ in hist)
    size = ceil(limit / GRID) + 1
    rows = [[0.0] * size]
    for _ in range(load_weights(file)[scope]["horizon"] - 1):
        old = rows[-1]
        row = [0.0] * size
        for n, choices in hist:
            for b in range(size):
                top = old[b]
                for c, v in choices:
                    if c > b:
                        break
                    top = max(top, v + old[b - c])
                row[b] += n * top / total
        rows.append(row)
    return rows


def value_at(row, remaining):
    x = max(0.0, remaining) / GRID
    j = int(x)
    return row[j] + (x - j) * (row[min(j + 1, len(row) - 1)] - row[j])


class Planner:
    """Reprice downstream offers after seeing the actual paid receipt."""

    def __init__(self, method="dp", weights=WEIGHTS):
        method, self.generalize = TRANSFER.get(method, (method, ""))
        if method not in STRATEGIES:
            raise ValueError("Unknown planner " + method)
        self.method = method
        self.weights = str(weights)
        self.obj = int(method not in ("strict", "strict_one"))
        self.context = method in CONTEXT
        self.shadow = method in ("shadow", "shadow_one")
        self.linear = Linear() if method == "linucb" else None
        self.prior = 1.0 if method in ("neutral", "one_neutral", "adaptive_neutral") else PRIOR
        self.use_audits = method not in (
            "blind",
            "neutral",
            "one_neutral",
            "adaptive_neutral",
            "adaptive_blind",
        )
        self.one = single(method)
        self.ignore_cost = method in ("myopic", "one_myopic", "adaptive_myopic")
        self.selected = None

    def continuation(self, key, money):
        return reserve(self.weights, key, money, self.one, self.prior, self.obj)

    def proxy(self, model):
        return TIERS[LEVEL[model]][0] if self.generalize == "tier" else model

    def estimate(self, offer):
        return reliability(offer) if self.use_audits else self.prior

    def select(self, v):
        if not v["options"]:
            return STOP
        if not v["history"]:
            mixed = not self.generalize and "ll" in v["options"]["direct"][0]["inputs"]
            key = v["limits"] + ("-mixed" if mixed else "-qwen")
            if "given" in v["task"]:
                key = "given" if v["task"]["given"] else "raw"
            elif "suite" in v["task"]:
                key = v["task"]["suite"] + "-" + key
            elif v["time"] + v["remaining"] == 24 and "core-" + key in load_weights(self.weights):
                key = "core-" + key
            self.frame = load_weights(self.weights)[key]
            if self.context:
                self.x = scale(from_view(v), self.frame["context"][v["task"]["kind"]])
            self.rows = self.continuation(key, v["initial"])
            self.selected = None
            if self.linear:
                self.linear.update(v["feedback"])
            if self.shadow:
                self.rate = price(self.frame["arms"], v["money"] / v["remaining"], self.one, self.prior)
        self.kind = v["task"]["kind"]
        self.by = shop_index(v)
        if self.generalize == "tier":
            for pair in TIERS[1:]:
                for alternative in pair[1:]:
                    self.by[pair[0]].extend(self.by[alternative])
        self.values = self.rows[v["remaining"] - 1]
        self.budget = v["money"]
        self.available = value_at(self.values, self.budget)
        if v["history"]:
            return self.again(v)
        return self.start(v)

    def loss(self, c):
        if self.shadow:
            return c * self.rate
        return 0.0 if self.ignore_cost else self.available - value_at(self.values, self.budget - c)

    def assign(self, v, name, models):
        offer = allocate(v, name, models, index=self.by, safe=self.use_audits, assess=self.estimate)
        if offer is None:
            return None
        act, shops, hold = offer
        price = 0.0
        for lot, s in zip(v["options"][name], shops):
            if s is None:
                continue
            m = s["model"]
            tag = self.kind + "/" + lot["role"].rstrip("0123456789") + "/" + self.proxy(m)
            est = self.frame["lengths"][tag]
            price += s["inp"] * lot["inputs"][m] + s["out"] * min(est, lot["cap"])
        return act, price, prod(self.estimate(s) for s in shops if s), hold

    def predict(self, r, conditional=None):
        level = (conditional or r["mean"])[self.obj]
        if self.context:
            level += sum(c * x for c, x in zip(r["coef"], self.x))
        return min(1.0, max(0.0, level))

    def candidates(self):
        return self.frame["arms"][self.kind]

    def start(self, v):
        picked = {}
        self.proposal = (0.0, 0.0, 1.0)
        best = (0.0, 0.0)
        action = STOP
        for r in self.candidates():
            name = r["op"]
            if name == "local":
                offer = (self.predict(r), 0.0)
                if "local" in v["choices"] and offer > best:
                    best = offer
                    action = {"submit": "local"}
                    self.selected = None
                    self.proposal = offer[0], 0.0, 1.0
                continue
            if name not in v["options"] or self.one and name in ("read", "pair", "fields"):
                continue
            key = name, tuple(r["models"])
            if key not in picked:
                picked[key] = self.assign(v, name, r["models"])
            if not picked[key]:
                continue
            act, price, chance, hold = picked[key]
            if r["last"]:
                pool = self.by[r["last"]]
                if not pool:
                    continue
                x, y, cap = r["future"]
                next_shop = min(pool, key=lambda s: (s["inp"] * x + s["out"] * cap) / self.estimate(s))
                if price + x * next_shop["inp"] + cap * next_shop["out"] > self.budget:
                    continue
                price += x * next_shop["inp"] + y * next_shop["out"]
                chance *= self.estimate(next_shop) ** (r["nlegs"] - len(r["models"]))
            quality = self.predict(r)
            if self.linear:
                quality, context = self.linear.predict(r, quality, v["task"], price, chance)
            merit = chance * quality - self.loss(price)
            if (merit, -price) > best:
                best = (merit, -price)
                action = act
                self.selected = r
                self.first_risk = picked[key][2]
                self.proposal = merit, price, chance
                if self.linear:
                    self.linear.pending[v["time"]] = context
        return action

    def again(self, v):
        if self.selected is None or (self.one and self.method not in ("adaptive_retry", *REMEDIES)):
            return STOP
        repair = (0.0, 0.0, STOP) if self.method in REPLACEMENTS else self.corrections(v)
        if self.method == "patch_only":
            return repair[-1]
        if (
            self.context
            and self.method not in ("adaptive_fixed", "adaptive_decompose")
            and v["history"][0] in ("direct", "plan")
            and self.frame["retry"]
        ):
            return self.revise(v, repair)
        if v["history"][0] not in ("read", "pair", "fields") or self.kind == "bundle":
            return repair[-1]
        state = condition(self.kind, v["receipts"], "rule" in v["choices"])
        best = (0.0, 0.0)
        action = STOP
        for r in self.frame["arms"][self.kind]:
            name = r["tail"]
            if r["op"] != self.selected["op"] or r["models"] != self.selected["models"]:
                continue
            if self.method in ("fixed_tail", "adaptive_fixed") and r is not self.selected:
                continue
            if name == "rule" and "rule" in v["choices"]:
                act, price, chance = {"submit": "rule"}, 0.0, 1.0
            elif name in v["options"]:
                offer = self.assign(v, name, r["last"])
                if not offer:
                    continue
                act, price, chance, hold = offer
                if None in act["shops"]:
                    continue
            else:
                continue
            u = self.predict(r, r["cond"].get(state))
            merit = self.first_risk * chance * u - self.loss(price)
            if (merit, -price) > best:
                best = (merit, -price)
                action = act
        return action

    def revise(self, v, repair):
        origin = v["history"][0]
        next_order = "plan" if origin == "direct" else "direct"
        if next_order not in v["options"]:
            return repair[-1]
        first = v["receipts"][0]
        signal = "default" if self.method == "retry_unconditional" else status(self.kind, first)
        if signal == "complete":
            return repair[-1]
        hist = self.frame["retry"]["/".join((self.kind, origin, self.proxy(first["model"])))]
        expected = hist["default"] if self.method == "retry_syntax" else hist.get(signal, hist["default"])
        kept = expected["retain"]
        if signal == "empty" or signal == "malformed" and self.kind in ("fin", "tat"):
            kept = 0.0
        best = repair
        for m in v["options"][next_order][0]["inputs"]:
            if self.generalize and not m.startswith("q"):
                continue
            a = self.assign(v, next_order, m)
            if a is None:
                continue
            act, price, chance, _ = a
            delta = self.first_risk * (chance * expected[m] - kept) - self.loss(price)
            if (delta, -price) > best[:2]:
                best = (delta, -price, act)
        return best[-1]

    def corrections(self, v):
        repair = (0.0, 0.0, STOP)
        if (
            self.kind == "bundle"
            and "patch" in v["options"]
            and self.obj == 1
            and self.method not in ("no_patch", "fixed_tail", "adaptive_fixed", "adaptive_decompose")
        ):
            repair = self.repair(v)
        return repair

    def repair(self, v):
        """Pay for unfilled rows only when expected additional accepted rows offset the risk."""
        best = (0.0, 0.0)
        action = STOP
        lots = v["options"]["patch"]
        filled = len({i for r in v["receipts"] for i in r["filled"]})
        retained = min(filled / 6, self.selected["mean"][1] * filled / max(1.0, self.selected["filled"]))
        for m in lots[0]["inputs"]:
            if self.generalize and not m.startswith("q"):
                continue
            order = sorted(
                range(len(lots)), key=lambda j: -self.frame["fixes"][lots[j]["role"] + "/" + m]
            )
            models = [None] * len(lots)
            for j in order:
                models[j] = m
                offer = self.assign(v, "patch", models)
                if offer is None:
                    continue
                act, price, chance, hold = offer
                added = sum(
                    self.frame["fixes"][lot["role"] + "/" + m] for lot, s in zip(lots, act["shops"]) if s
                )
                delta = self.first_risk * (chance * (retained + added) - retained) - self.loss(price)
                if (delta, -price) > best:
                    best = (delta, -price)
                    action = act
        return (*best, action)


class Integrated(Planner):
    """Compare a new commission, a draft revision and stopping in a shared wallet."""

    def __init__(self, method, weights=WEIGHTS):
        super().__init__("adaptive", weights)
        self.rows_enabled = method != "with_checks"
        self.checks_enabled = method != "with_rows"

    def start(self, v):
        action = super().start(v)
        if self.rows_enabled and "rows" in v["options"]:
            from .rows import full_order

            return full_order(self, v, action, "row_value")
        return action

    def corrections(self, v):
        best = super().corrections(v)
        if self.rows_enabled and "amend" in v["options"] and v["history"][0] in ("direct", "plan"):
            from .rows import changes

            report = changes(self, v, "row_review")
            if report[:2] > best[:2]:
                best = report
        if self.checks_enabled and "verify" in v["options"]:
            from .checks import revisions

            check = revisions(self, v, "value")
            if check[:2] > best[:2]:
                best = check
        return best
