"""Known-institution track. Refit the contract prior from random training transactions.

The estimator takes only the public zone, advertised service and a histogram
of (number of orders, number of breached contracts) per training storefront.
No persistent identifier, fulfillment backend or seller role is a feature.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from math import log
from pathlib import Path
import argparse, json
from .catalog import LEVEL
from .dataio import DEFAULT, read_deck
from .engine import schedule
from .invoice import Beliefs, TYPES, RATES, prior, FILE
from .response import Response
from .supply import market
from .terms import regime, unit

FILE_PRIORS = DEFAULT.parent / "calibration.json"
SOURCES = "ABCDEH"
SUPPORT = (0.0, *RATES)


def train_orders(cards, blocks=12):
    if len(cards) != 240:
        raise ValueError("Use only the 240 training cards")
    mix = "ll" in cards[0]["nodes"][0]["shown"]
    belief = Response(cards)
    counts = {k: defaultdict(Counter) for k in SOURCES}
    for layout in range(blocks):
        for rot in range(12 if mix else 1):
            kw = dict(
                layout=825511 + layout * 191,
                order=678209 + layout * 137,
                cycle=rot,
                supply="mixed" if mix else "qwen",
                pilot=not mix,
                seconds=6.4,
                queue=0.5,
                quantum=0.75,
            )
            markets = {k: market(regime(k, **kw))[0] for k in SOURCES}
            _, lanes = market(regime("H", **kw))
            cfg = regime("H", **kw)
            n = Counter()
            hits = {k: Counter() for k in SOURCES}
            for t, row in enumerate(schedule(cards, cfg)):
                for b, j in row:
                    card = cards[j]
                    lot = card["nodes"][card["first"]["direct"]]
                    valid = [
                        s
                        for k in lanes[b]
                        if (s := markets["H"][k]).model in lot["shown"]
                        and (s.p * lot["inputs"][s.model] + s.o * 256) * (1 + lanes[b][k]) <= 650 * 40
                    ]
                    if not valid:
                        raise ValueError("No eligible supplier")
                    k = valid[
                        min(len(valid) - 1, int(unit(cfg.layout, 947, rot, b, j) * len(valid)))
                    ].shop
                    n[k] += 1
                    for src in SOURCES:
                        # Independent, isolated direct transactions. A training evaluator emits only the breach bit.
                        s = markets[src][k]
                        mode, _, _, _, z = belief.choose(
                            s, lot["role"], lot["inputs"], 256, card["task"]["kind"], (b, t, 0, 0)
                        )
                        breach = s.at(lot, 256, mode, z.actual if z else None)[-1]
                        hits[src][k] += int(breach)
            assert hits["D"] == hits["A"] and hits["C"] == hits["E"]
            assert not sum(hits["H"].values()) and sum(n.values()) == 240
            for k, trades in n.items():
                shop = markets["H"][k]
                for src in SOURCES:
                    counts[src][shop.zone + "/" + shop.model][trades, hits[src][k]] += 1
    return counts


def estimate(group, counts):
    """Penalized mixture fit. Two units of prior mass spread over the positive risk support.
    Observations are grouped by shop. This is a predictive composite likelihood, not a
    sampling model for deterministic order-level behavior.
    """
    zone, m = group.split("/")
    default = prior(zone, LEVEL[m])
    clean = default[0]
    n = sum(a * weight for (a, _), weight in counts.items())
    bad = sum(b * weight for (_, b), weight in counts.items())
    if clean == 1:
        assert bad == 0
        return default, dict(
            orders=n, breaches=0, sellers=sum(counts.values()), pre=0.0, post=0.0, change=0.0, steps=0
        )
    obs = [([r**k * (1 - r) ** (a - k) for r in SUPPORT], w) for (a, k), w in sorted(counts.items())]
    # The public fraction of plain sellers is fixed. The remaining group can also have zero risk.
    pseudocount = [0.5] + [2.0 / len(RATES)] * len(RATES)
    x = [v / sum(pseudocount) for v in pseudocount]

    def obj(x):
        def prob(row):
            return clean * row[0] + (1 - clean) * sum(z * p for z, p in zip(x, row))

        return sum(w * log(prob(row)) for row, w in obs) + sum(v * log(z) for v, z in zip(pseudocount, x))

    first = old = obj(x)
    for it in range(1, 2001):
        assign = pseudocount.copy()
        for row, w in obs:
            active = [(1 - clean) * z * p for z, p in zip(x, row)]
            prob = clean * row[0] + sum(active)
            for j, z in enumerate(active):
                assign[j] += w * z / prob
        x = [z / sum(assign) for z in assign]
        now = obj(x)
        if now < old - 1.0e-8:
            raise ArithmeticError("mixture update")
        if now - old <= 1.0e-10:
            break
        old = now
    else:
        raise ArithmeticError("mixture did not converge")
    risk = [clean + (1.0 - clean) * x[0]]
    for j, (name, r) in enumerate(TYPES[1:], 1):
        risk.append(default[j] * len(RATES) * x[SUPPORT.index(r)])
    assert abs(sum(risk) - 1.0) < 1.0e-10
    mean = lambda a: sum(w * r for w, (_, r) in zip(a, TYPES))
    return tuple(risk), dict(
        orders=n,
        breaches=bad,
        sellers=sum(counts.values()),
        pre=mean(default),
        post=mean(risk),
        change=now - first,
        steps=it,
    )


def train(cards, blocks=12):
    counts = train_orders(cards, blocks)
    models = {}
    log = []
    for source, buckets in counts.items():
        learned = {}
        for group, d in sorted(buckets.items()):
            coeff, meta = estimate(group, d)
            learned[group] = coeff
            log.append(dict(source=source, group=group, **meta))
        models[source] = learned
    assert models["A"] == models["D"] and models["C"] == models["E"]
    return dict(blocks=blocks, trained=models, summary=log)


@lru_cache
def load(file):
    return json.loads(Path(file).read_text())["trained"]


class Calibrated(Beliefs):
    def __init__(self, source, weights=FILE_PRIORS, rates=FILE):
        super().__init__(True, True, rates)
        self.law = load(weights)[source]

    def update(self, v):
        for o in v["offers"]:
            key = o["zone"] + "/" + o["model"]
            if key in self.law:
                self.evidence.setdefault(o["shop"], self.law[key])
        super().update(v)


def apply(buyer, source, weights=FILE_PRIORS, rates=FILE):
    from .value import ValueBuyer
    from .invoice import InvoiceBuyer

    if source not in SOURCES:
        raise ValueError(source)
    update = Calibrated(source, weights, rates)
    if isinstance(buyer, ValueBuyer):
        buyer.filter = update
    elif isinstance(buyer, InvoiceBuyer):
        buyer.beliefs = update
    else:
        raise ValueError(type(buyer).__name__)
    return buyer


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--deck", type=Path, default=DEFAULT)
    p.add_argument("--blocks", type=int, default=12)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.deck.name not in ("train.jsonl.gz", "train-pilot.jsonl.gz", "train-b2.jsonl.gz") or a.blocks < 1:
        p.error("Use training cards and a positive number of openings")
    if a.output.exists():
        p.error("Use a new path for training")
    values = train(read_deck(a.deck), a.blocks)
    with a.output.open("x") as f:
        json.dump(values, f, sort_keys=True, separators=(",", ":"))
    for e in SOURCES:
        d = [r for r in values["summary"] if r["source"] == e]
        print(
            e,
            len(d),
            sum(r["orders"] for r in d),
            sum(r["breaches"] for r in d),
            max(r["steps"] for r in d),
            flush=True,
        )


if __name__ == "__main__":
    main()
