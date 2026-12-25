"""Item-level contracts on six-question reports. No reference type is visible at decision time."""

from collections import defaultdict
from statistics import mean
import re
from .buyers import STOP
from .fit import lookup
from .review import basket
from .planning import Planner, WEIGHTS

ROW_BUYERS = (
    "row_review",
    "row_missing",
    "row_pooled",
    "row_blind",
    "row_six",
    "row_uniform",
    "row_value",
    "adaptive_review",
)


def category(question):
    q = question.lower()
    if re.search(r"\b(percent(?:age)?|proportion|ratio|rate|margin|share of)\b|%", q):
        return "ratio"
    if re.search(
        r"\b(difference|change|increase|decrease|grew|growth|decline|average|sum|total|more|less|many|much|combined)\b",
        q,
    ):
        return "quantity"
    return "other"


def learn(cards, limit, mixed):
    # Within the training report, compare each valid paid correction with the same original row.
    units = defaultdict(list)
    paired = defaultdict(list)
    for c in cards:
        if "unit1" not in c["first"]:
            continue

        def node(role):
            return c["nodes"][c["first"][role]]

        def models(n):
            return [m for m in n["shown"] if mixed or m[0] == "q"]

        for i, group in enumerate(c["task"]["rows"], 1):
            unit = node(f"unit{i}")
            outcomes = {}
            for m in models(unit):
                entry = lookup(unit, m, limit)
                s = entry["score"]
                hit = int(i in s["ids"])
                valid = i in s["filled"]
                outcomes[m] = hit, valid
                for g in ("all", group):
                    units[m, g].append(hit)
            for op in ("direct", "plan"):
                one = node(op)
                for m in models(one):
                    first = lookup(one, m, limit)["score"]
                    old = int(i in first["ids"])
                    filled = int(i in first["filled"])
                    for g in ("all", group):
                        samples = paired[f"{op}/{m}/{filled}/{g}"]
                        samples.append(
                            dict(
                                old=old,
                                **{
                                    name: ((hit - old) if valid else 0.0)
                                    for name, (hit, valid) in outcomes.items()
                                },
                            )
                        )
    if not units:
        return {}

    def shrink(nums, prior):
        return (sum(nums) + 6 * prior) / (len(nums) + 6)

    singles = {f"{m}/{g}": shrink(vals, mean(units[m, "all"])) for (m, g), vals in units.items()}
    result = {}
    for k, obs in sorted(paired.items()):
        pool = paired[k.rsplit("/", 1)[0] + "/all"]
        result[k] = {m: shrink([r[m] for r in obs], mean(r[m] for r in pool)) for m in obs[0]}
    values = {
        m: [sum(u[j : j + 6]) / 6.0 for j in range(0, len(u), 6)]
        for (m, g), u in units.items()
        if g == "all"
    }
    return dict(solo=singles, paired=result, values=values)


def full_order(buyer, v, base, mode):
    def group(label):
        return "all" if mode == "row_uniform" else label

    if "rows" not in v["options"] or mode not in ("row_six", "row_value", "row_uniform"):
        return base
    solo = buyer.frame["rows"]["solo"]
    keys = list(v["options"]["rows"][0]["inputs"])

    def quality(j, m):
        return solo.get(m + "/" + group(v["task"]["rows"][j]), solo[m + "/all"])

    choices = [[m] * 6 for m in keys]
    if mode != "row_uniform":
        choices.append([max(keys, key=lambda m: quality(j, m)) for j in range(6)])
    best = None
    action = base
    if mode == "row_value":
        best = (0.0, 0.0)
        if buyer.selected:
            r = buyer.selected
            _, price, chance, _ = buyer.assign(v, r["op"], r["models"])
            best = (buyer.predict(r) * chance - buyer.loss(price), -price)
    for models in choices:
        a = buyer.assign(v, "rows", models)
        if not a:
            continue
        act, price, chance, _ = a
        u = mean(quality(i, m) for i, m in enumerate(models))
        index = chance * u - buyer.loss(price), -price
        if best is None or index > best:
            best = index
            action = act
    return action


def changes(buyer, v, mode):
    op = v["history"][0]
    reply = v["receipts"][0]
    old = reply["model"]
    hist = buyer.frame["rows"]["paired"]
    rows = []
    for i, group in enumerate(v["task"]["rows"], 1):
        key = "all" if mode == "row_pooled" else group
        prefix = f"{op}/{old}/{int(i in reply['filled'])}/"
        rows.append(hist.get(prefix + key, hist.get(prefix + "all", {})))
    retained = sum(x.get("old", 0.0) for x in rows) / 6
    gains = [
        {m: value / 6 for m, value in rec.items() if m != "old"}
        if mode != "row_missing" or i not in reply["filled"]
        else {}
        for i, rec in enumerate(rows, 1)
    ]
    return basket(buyer, v, "amend", retained, gains, neutral=mode == "row_blind")


class RowBuyer(Planner):
    """Commission the most valuable next question while the marginal wallet gain is positive."""

    def __init__(self, mode, weights=WEIGHTS):
        super().__init__("adaptive_one" if mode == "adaptive_review" else "one", weights=weights)
        self.mode = mode

    def start(self, v):
        return full_order(self, v, super().start(v), self.mode)

    def again(self, v):
        if self.mode in ("row_six", "row_value", "row_uniform") or "amend" not in v["options"]:
            return STOP
        return changes(self, v, self.mode)[-1]
