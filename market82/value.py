"""Stagewise procurement under a binding wallet. Public observations only.

A training return vector is indexed by training parent, never by a test label. In a
scenario the buyer may stop or choose one available second basket. The reported
paired dispersion is a selection penalty, not a confidence bound after search.
"""

from collections import Counter
from math import sqrt
from .buyers import STOP, buy
from .invoice import Beliefs, FILE, TYPES
from .planning import Planner, WEIGHTS
from .recourse import STRUCTURAL, RECOVERY, KEEP, observed

J = ("value_00", "value_10", "value_01", "value_11")
VARIANTS = (
    "mean",
    "cautious",
    "blind",
    "public",
    "private",
    "neutral",
    "static",
    "myopic",
    "context",
    "independent",
    "later",
)


def se(vals):
    n = len(vals)
    if n <= 1:
        return 0.0
    m = sum(vals) / n
    return sqrt(sum((y - m) ** 2 for y in vals) / (n * (n - 1)))


def dispersion(a, b, paired=True):
    if not paired:
        return (se(a) ** 2 + se(b) ** 2) ** 0.5
    return se([x - y for x, y in zip(a, b, strict=True)])


def clamp(x):
    return min(1.0, max(0.0, x))


class Simple(Planner):
    """Direct-only controls; the champion is fixed by the training average over all parents."""

    def __init__(self, name, weights=WEIGHTS):
        super().__init__("one", weights)
        self.simple = name
        self.fixed = None

    def start(self, v):
        if self.simple in ("avoid", "affordable"):
            if self.simple == "avoid":
                v = dict(v, offers=[s for s in v["offers"] if not s["flags"]])
            return buy(v, "direct")
        if self.fixed is None:
            total = Counter()
            for arms in self.frame["arms"].values():
                for r in arms:
                    if r["op"] == "direct":
                        total[r["models"][0]] += r["mean"][1] * r["n"]
            self.fixed = max(total, key=total.get)
        if self.simple == "champion":
            return buy(v, "direct", self.fixed)
        for r in sorted(self.candidates(), key=lambda x: -x["mean"][1]):
            if r["op"] not in ("direct", "plan", "skim", "events", "local"):
                continue
            if r["op"] == "local" and "local" in v["choices"]:
                return {"submit": "local"}
            if r["op"] in v["options"]:
                act = buy(v, r["op"], r["models"])
                if act != STOP:
                    return act
        return STOP

    def again(self, v):
        return STOP


class ValueBuyer(Planner):
    """Empirical two-stage value, Bayesian contract filter and paired gate."""

    def __init__(self, name="value_11", weights=WEIGHTS, rates=FILE):
        _, m, *args = name.split("_")
        if m not in ("00", "01", "10", "11") or len(args) > 1 or (args and args[0] not in VARIANTS):
            raise ValueError(name)
        self.split = m[0] == "1"
        self.recover = m[1] == "1"
        super().__init__("adaptive" if self.split else "adaptive_one", weights)
        self.mode = mode = args[0] if args else "base"
        self.penalty = {"mean": 0.0, "cautious": 1.0}.get(mode, 0.5)
        self.context_scale = 1.0 if mode == "context" else 0.0
        self.filter = Beliefs(
            mode not in ("private", "blind", "neutral"), mode not in ("public", "blind", "neutral"), rates
        )
        self.ignore_cost = mode == "myopic"
        self.use_audits = mode != "neutral"
        if mode == "neutral":
            self.prior = 1.0
        self.trace = []
        self.last_diagnostic = {}
        self.joint = mode != "independent"

    def estimate(self, offer):
        return 1.0 if self.mode == "neutral" else self.filter.estimate(offer)

    def select(self, v):
        self.filter.update(v)
        if not v["history"]:
            self.last_diagnostic = {}
        elif (
            self.mode != "later"
            and self.filter.invoices
            and v["receipts"]
            and all(r["cap"] == 256 and r["model"] != "q0" for r in v["receipts"])
        ):
            self.first_risk = clamp(self.filter.early)
        if v["history"] and not v["options"] and len(v["choices"]) >= 2:
            # Use only a syntax failure of the new whole answer to fall back to an earlier paid candidate.
            from .context import status

            if v["history"][-1] in ("plan", "direct") and v["history"][0] in v["choices"]:
                kind = v["task"]["kind"]
                if (
                    status(kind, v["receipts"][-1]) in ("empty", "malformed")
                    and status(kind, v["receipts"][0]) == "complete"
                ):
                    return {"submit": v["history"][0]}
        return super().select(v)

    def assign(self, v, name, models):
        offer = super().assign(v, name, models)
        if not offer or not self.joint or self.mode == "neutral":
            return offer
        action, price, p, hold = offer
        counts = Counter(z for z in action["shops"] if z)
        if len(counts) == sum(counts.values()):
            return offer
        # Actions are conditionally iid in the buyer's prior, correlated after mixing over latent seller types.
        risk = 1.0
        for key, k in counts.items():
            o = self.filter.offers[key]
            risk *= sum(w * (1 - r) ** k for w, (_, r) in zip(self.filter.posterior(o), TYPES))
        return action, price, risk, hold

    def prepare(self, v):
        self.corrections = {}
        if self.context_scale:
            for r in self.candidates():
                self.corrections[r["op"], tuple(r["models"]), r["tail"] or KEEP, r["last"]] = sum(
                    a * b for a, b in zip(r["coef"], self.x)
                )
        self.requotes = {}
        self.plan_prices = {}

    def quality(self, h, plan):
        name, m, z = plan[:3]
        if not self.context_scale:
            return z
        op, ms = h["op"], tuple(h["ms"])
        if name in ("direct", "plan"):
            op, ms, name, m = name, (m,), KEEP, ""
        return clamp(z + self.context_scale * self.corrections.get((op, ms, name, m), 0.0))

    def future(self, v, plan, cost):
        name, m, _, count, x, y, cap = plan
        if not m:
            return 0.0, 1.0
        if name in ("direct", "plan"):
            key = name, m
            if key not in self.requotes:
                self.requotes[key] = self.assign(v, name, m)
            quote = self.requotes[key]
            if not quote or cost + quote[3] > self.budget + 1.0e-7:
                return None
            return quote[1], quote[2]
        key = m, x, y, cap, count
        if key not in self.plan_prices:
            o = min(
                self.by[m],
                key=lambda o: (x * o["inp"] + cap * o["out"]) / max(0.1, self.estimate(o)),
                default=None,
            )
            self.plan_prices[key] = (
                None
                if not o
                else (
                    x * o["inp"] + cap * o["out"],
                    x * o["inp"] + y * o["out"],
                    self.estimate(o) ** count,
                )
            )
        value = self.plan_prices[key]
        if not value or cost + value[0] > self.budget + 1.0e-7:
            return None
        return value[1:]

    def chosen(self, h, v, plans, cost, p, *, seen=False):
        # The always-available baseline is a paid submission (or zero if it produced no candidate).
        best = (-self.loss(cost), 0.0, STOP, None, p)
        previous = None
        simple = None
        for plan in plans:
            name, m = plan[:2]
            if name in (KEEP, "rule"):
                c = h["op"] if name == KEEP else "rule"
                if seen and c not in v["choices"]:
                    continue
                u = self.quality(h, plan)
                score = p * u - self.loss(cost)
                simple = plan
                best = (score, 0.0, {"submit": c}, name + "/" + m, p)
                previous = u
                break
        for plan in plans:
            name, m = plan[:2]
            if name in (KEEP, "rule"):
                continue
            if name in RECOVERY and not self.recover:
                continue
            if seen:
                if name not in v["options"]:
                    continue
                offer = self.assign(v, name, m)
                if not offer or None in offer[0]["shops"]:
                    continue
                a, c, q, hold = offer
            else:
                est = self.future(v, plan, cost)
                if not est:
                    continue
                c, q = est
                a = None
            merit = p * q * self.quality(h, plan) - self.loss(cost + c)
            key = name + "/" + m
            if simple and merit > best[0] and self.penalty and name in RECOVERY:
                old = h["values"][simple[0] + "/" + simple[1]]
                adjusted = dispersion(
                    [p * q * z for z in h["values"][key]], [p * z for z in old], self.joint
                )
                merit -= self.penalty * adjusted
            if (merit, -c) > best[:2]:
                best = merit, -c, a, key, p * q
        return best, previous

    @staticmethod
    def returns(h, decisions):
        vals = []
        for j, s in enumerate(h["states"]):
            _, _, _, name, p = decisions[s]
            vals.append(0.0 if name is None else p * h["values"][name][j])
        return vals

    def start(self, v):
        self.prepare(v)
        n = self.frame["arms"][self.kind][0]["n"]
        base = (0.0, 0.0, STOP, None, 1.0, [0.0] * n)
        candidates = []
        if "local" in v["choices"]:
            r = next(r for r in self.candidates() if r["op"] == "local")
            base = (r["mean"][1], 0.0, {"submit": "local"}, None, 1.0, r["scores"])
        for h in self.frame["recourse"][self.kind]:
            name = h["op"]
            split = name in STRUCTURAL
            if (split and not self.split) or name not in v["options"]:
                continue
            quote = self.assign(v, name, h["ms"])
            if not quote:
                continue
            act, cost, p, hold = quote
            net = 0.0
            paths = {}
            for state, (freq, plans) in h["cases"].items():
                current = h["unconditional"] if self.mode == "static" else plans
                z, _ = self.chosen(h, v, current, cost, p)
                paths[state] = z
                net += freq * z[0]
            if split:
                candidates.append((net, -cost, act, h, p, paths))
            elif (net, -cost) > base[:2]:
                base = (net, -cost, act, h, p, self.returns(h, paths))
        best = base
        diagnostic = dict(
            anchor=base[0], anchor_action=base[2].get("buy", "stop"), feasible=len(candidates)
        )
        if self.split and "rows" in v["options"]:
            models = list(v["options"]["rows"][0]["inputs"])
            hist = self.frame["rows"]["solo"]
            for m in models:
                out = self.assign(v, "rows", m)
                if not out:
                    continue
                act, c, p, _ = out
                u = sum(hist.get(m + "/" + g, hist[m + "/all"]) for g in v["task"]["rows"]) / 6.0
                # The training commission vector is aligned with the other paths.
                vals = [p * z for z in self.frame["rows"]["values"][m]]
                penalty = self.penalty * dispersion(vals, base[-1], self.joint)
                value = p * u - self.loss(c) - penalty
                if (value, -c) > best[:2]:
                    best = value, -c, act, None, p, vals
        for net, c, act, h, p, paths in candidates:
            if (net, c) <= best[:2]:
                continue
            vals = self.returns(h, paths)
            penalty = self.penalty * dispersion(vals, base[-1], self.joint)
            if (net - penalty, c) > best[:2]:
                best = net - penalty, c, act, h, p, vals
                diagnostic["penalty"] = penalty
        val, price, action, self.selected, self.first_risk, _ = best
        diagnostic.update(
            predicted=val, p=self.first_risk, choice=action.get("buy", action.get("submit", "stop"))
        )
        self.last_diagnostic = diagnostic
        self.trace.append(diagnostic)
        return action

    def again(self, v):
        if not self.selected:
            return STOP
        state = observed(self.kind, v["history"][0], v["receipts"], "rule" in v["choices"])
        h = self.selected
        case = h["cases"].get(state)
        choices = case[1] if case and self.mode != "static" else h["unconditional"]
        first = self.first_risk
        best, retained = self.chosen(h, v, choices, 0.0, first, seen=True)
        action = best[2]
        supplemental = (0.0, 0.0, STOP)
        if self.recover:
            if "amend" in v["options"] and v["history"][0] in ("direct", "plan"):
                from .rows import changes

                supplemental = changes(self, v, "row_review")
            if "verify" in v["options"]:
                from .checks import revisions

                supplemental = revisions(self, v, "value")
            if supplemental[0] > 1.0e-9 and supplemental[:2] > (
                best[0] - first * (retained or 0.0),
                best[1],
            ):
                action = supplemental[2]
        return action
