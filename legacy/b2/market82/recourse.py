"""A two-stage decision rule that values information before the first payment."""

from collections import Counter, defaultdict
from statistics import mean
from .buyers import STOP
from .context import status
from .engine import patch
from .fit import condition, options, lookup
from .planning import Planner, WEIGHTS

NAMES = ("recourse", "recourse_one", "recourse_split", "recourse_retry", "recourse_static")
STRUCTURAL = ("pair", "read", "fields")
RECOVERY = ("patch", "plan", "direct")
KEEP = "keep"


def observed(k, name, replies, can_execute):
    if name in STRUCTURAL and k != "bundle":
        return condition(k, replies, can_execute)
    if k == "bundle":
        return status(k, {"filled": {i for x in replies for i in x["filled"]}})
    return status(k, replies[0])


def train_scenarios(cards, limit, mixed, *, paired=False):
    """Fit receipt frequencies and paired conditional returns using training labels only."""
    pool = defaultdict(list)
    for card in cards:
        kind = card["task"]["kind"]
        first = card["first"]

        def get(role):
            return card["nodes"][first[role]]

        direct = {}
        for action in ("direct", "plan"):
            n = get(action)
            for m in n["shown"]:
                if mixed or m[0] == "q":
                    z = lookup(n, m, limit)
                    direct[action, m] = (z["score"]["points"], [(n["inputs"][m], z["n"], 256)])
        roles = {
            "pair": ["left", "right"],
            "fields": ["attributesA", "attributesB"] if kind == "tanq" else ["shots", "fouls"],
        }
        heads = {}
        for head, (tail, last), _, state, result, _, extra in options(card, limit, mixed):
            op, ms = head
            if head not in heads:
                zs = [lookup(get(r), m, limit) for r, m in zip(roles.get(op, [op]), ms)]
                obs = observed(kind, op, [z["signal"] for z in zs], state == "date")
                outcomes = {}
                if limit == "open":
                    for (a, m), entry in direct.items():
                        if a == op:
                            continue
                        if a == "direct" and not (op == "plan" or op in STRUCTURAL and kind != "bundle"):
                            continue
                        outcomes[a, m] = entry
                    if kind == "bundle":
                        filled = {i for z in zs for i in z["signal"]["filled"]}
                        missing = [get(f"fix{i}") for i in range(1, 7) if i not in filled]
                        if missing:
                            for m in missing[0]["shown"]:
                                if not mixed and m[0] != "q":
                                    continue
                                updates = [lookup(n, m, limit) for n in missing]
                                result2 = patch([z["score"] for z in zs + updates])
                                future = [(n["inputs"][m], t["n"], 256) for n, t in zip(missing, updates)]
                                outcomes["patch", m] = (result2["points"], future)
                heads[head] = (obs, outcomes)
            outcomes = heads[head][1]
            if tail == "rule" and kind == "wiki" and state != "date":
                continue
            if last and not extra:
                continue
            outcomes[tail or KEEP, last] = (result["points"], extra)
        for head, entry in heads.items():
            pool[(kind, *head)].append(entry)

    grouped = defaultdict(list)
    for (kind, op, ms), values in sorted(pool.items()):
        counts = Counter(s for s, _ in values)
        by = defaultdict(list)
        priors = defaultdict(list)
        for state, rows in values:
            for key, (u, bills) in rows.items():
                by[state, key].append((u, bills))
                priors[key].append((u, bills))

        def plan(key, sample, k=6):
            name, m = key
            value = (sum(u for u, b in sample) + k * mean(r[0] for r in priors[key])) / (len(sample) + k)
            counts = [len(b) for u, b in sample]
            expected = [mean(sum(t[j] for t in b) for u, b in sample) for j in range(3)]
            return [name, m, value, mean(counts), *expected]

        cases = {
            state: [
                count / len(values),
                [plan(key, by[state, key]) for key in sorted(priors) if (state, key) in by],
            ]
            for state, count in sorted(counts.items())
        }
        fallback = [plan(key, priors[key], 0) for key in sorted(priors)]
        record = dict(op=op, ms=ms, cases=cases, unconditional=fallback)
        if paired:
            # Only measurements on training requests. Each vector uses the same parent ordering.
            # Zero is the return when a proposed follow-up is unavailable in that history.
            record["values"] = {
                name + "/" + m: [row.get((name, m), (0, None))[0] for _, row in values]
                for name, m in sorted(priors)
            }
            record["states"] = [s for s, _ in values]
        grouped[kind].append(record)
    return dict(grouped)


class Recourse(Planner):
    """The reservation table is shared with the empirical-mean planner."""

    def __init__(self, mode="recourse", weights=WEIGHTS):
        self.recovery = mode in ("recourse", "recourse_retry", "recourse_static")
        self.static = mode == "recourse_static"
        only = mode in ("recourse_one", "recourse_retry")
        super().__init__("one" if only else "dp", weights=weights)

    def estimate_order(self, v, plan, paid):
        name, m, u, count, x, y, cap = plan
        if not m:
            return 0.0, 1.0
        if not self.recovery and name in RECOVERY:
            return None
        if not self.by[m]:
            return None
        if name in ("direct", "plan"):
            offer = self.assign(v, name, m)
            if not offer or paid + offer[3] > v["money"]:
                return None
            return offer[1], offer[2]
        shop = min(self.by[m], key=lambda s: (s["inp"] * x + s["out"] * cap) / self.estimate(s))
        if paid + x * shop["inp"] + cap * shop["out"] > v["money"]:
            return None
        return x * shop["inp"] + y * shop["out"], self.estimate(shop) ** count

    def start(self, v):
        best = (0.0, 0.0)
        action = STOP
        if "local" in v["choices"]:
            local = next(r for r in self.frame["arms"][self.kind] if r["op"] == "local")
            if local["mean"][1] > 0:
                best = (local["mean"][1], 0.0)
                action = {"submit": "local"}
        for head in self.frame["recourse"][self.kind]:
            name = head["op"]
            if self.one and name in STRUCTURAL:
                continue
            purchase = self.assign(v, name, head["ms"])
            if not purchase:
                continue
            act, cost, chance, _ = purchase
            values = defaultdict(float)
            merit = 0.0
            floor = -self.loss(cost)
            for freq, choices in head["cases"].values():
                option = floor
                for plan in choices:
                    offer = self.estimate_order(v, plan, cost)
                    if not offer:
                        continue
                    fee, probability = offer
                    value = chance * probability * plan[2] - self.loss(cost + fee)
                    option = max(option, value)
                    values[plan[0], plan[1]] += freq * (value - floor)
                merit += freq * option
            if self.static:
                merit = floor + max([0.0, *values.values()])
            if (merit, -cost) > best:
                best = (merit, -cost)
                self.selected = head
                self.first_risk = chance
                action = act
        return action

    def again(self, v):
        if not self.selected:
            return STOP
        state = observed(self.kind, v["history"][0], v["receipts"], "rule" in v["choices"])
        plan = self.selected["cases"].get(state)
        choices = plan[1] if plan else self.selected["unconditional"]
        best = (0.0, 0.0)
        action = STOP
        for name, m, u, _, _, _, _ in choices:
            if name in RECOVERY and not self.recovery:
                continue
            if name in (KEEP, "rule"):
                choice = v["history"][0] if name == KEEP else "rule"
                if choice not in v["choices"]:
                    continue
                act, price, risk = {"submit": choice}, 0.0, 1.0
            else:
                if name not in v["options"]:
                    continue
                offer = self.assign(v, name, m)
                if not offer:
                    continue
                act, price, risk, hold = offer
                if any(s is None for s in act["shops"]):
                    continue
            v2 = (self.first_risk * risk * u - self.loss(price), -price)
            if v2 > best:
                best = v2
                action = act
        return action
