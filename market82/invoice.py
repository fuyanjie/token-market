"""Update shop beliefs from the focal buyer's receipts and delayed public audits."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
from math import prod
from pathlib import Path

from .catalog import LEVEL, SUBSTITUTE
from .dataio import DEFAULT, read_deck
from .planning import Planner, WEIGHTS
from .supply import book, MODES, limit, charge

FILE = DEFAULT.parent / "invoice.json"
RATES = (0.1, 0.3, 0.5, 0.7, 0.9)
TYPES = [("plain", 0.0)] + [(role, r) for role in MODES for r in RATES]
BUYERS = {
    "invoice_flag": "adaptive",
    "invoice_prior": "adaptive",
    "invoice_public": "adaptive",
    "invoice_private": "adaptive",
    "invoice_later": "adaptive",
    "invoice": "adaptive",
    "invoice_one": "adaptive_one",
    "invoice_split": "adaptive_decompose",
    "invoice_retry": "adaptive_retry",
}


def feature(m, n, chars):
    floor = book()["floor"][LEVEL[m]]
    band = (
        0
        if n < floor
        else 1
        if n == floor
        else 2
        if n < 48
        else 3
        if n == 48
        else 4
        if n < 128
        else 5
        if n == 128
        else 6
        if n < 256
        else 7
    )
    return band * 3 + (0 if chars < 1.5 * n else 1 if chars < 4 * n else 2)


def cell(kind, role, m):
    return f"{m}/{kind}/{role.rstrip('0123456789')}"


def fit(cards):
    counts = defaultdict(lambda: [[0] * 24 for _ in range(4)])
    for c in cards:
        kind = c["task"]["kind"]
        for node in c["nodes"]:
            for m in node["shown"]:
                if m == "q0":
                    continue
                key = cell(kind, node["role"], m)
                for i, mode in enumerate(("honor", *MODES)):
                    seq = node["records"][SUBSTITUTE[m] if mode == "swap" else m]
                    bound = limit(mode, 256)
                    x = seq[str(bound)] if seq["256"]["n"] > bound else seq["256"]
                    z = feature(m, charge(mode, m, x["n"], 256), x["signal"]["chars"])
                    counts[m][i][z] += 1
                    counts[key][i][z] += 1
    fits = {}
    for k, rows in counts.items():
        ref = counts[k.split("/")[0]]
        prob = []
        for row, pooled in zip(rows, ref):
            prior = [(x + 0.5) / (sum(pooled) + 12) for x in pooled]
            if "/" in k:
                prob.append([(x + 8 * a) / (sum(row) + 8) for x, a in zip(row, prior)])
            else:
                prob.append(prior)
        fits[k] = [[p[z] / prob[0][z] for p in prob[1:]] for z in range(24)]
    return fits


@lru_cache
def read(path):
    return json.loads(Path(path).read_text())


@lru_cache
def prior(zone, level):
    h = Counter(s["group"] for s in book()["shops"] if s["zone"] == zone and s["level"] == level)
    return tuple(h[k] / sum(h.values()) / (len(RATES) if r else 1) for k, r in TYPES)


class Beliefs:
    """Discrete mixture over roles and rates. The true seller may also adapt over time."""

    def __init__(self, audits, invoices, rates=FILE):
        self.audits = audits
        self.invoices = invoices
        self.rates = read(rates) if invoices else {}
        self.evidence = {}
        self.offers = {}
        self.last = {}
        self.scores = {}
        self.seen = Counter()
        self.early = 1.0

    def posterior(self, o):
        shop = o["shop"]
        p = self.evidence.get(shop) or prior(o["zone"], LEVEL[o["model"]])
        if self.audits and o["scans"]:
            k = o["flags"]
            n = o["scans"] - k
            w = [mass * (0.9 * r) ** k * (1 - 0.9 * r) ** n for mass, (_, r) in zip(p, TYPES)]
            s = sum(w)
            if s:
                return tuple(a / s for a in w)
        return p

    def estimate(self, o):
        key = o["shop"]
        if key not in self.scores:
            self.scores[key] = sum(w * (1 - r) for w, (_, r) in zip(self.posterior(o), TYPES))
        return self.scores[key]

    def observe(self, t, kind, receipts):
        unseen = receipts[self.seen[t] :]
        self.seen[t] = len(receipts)
        terms = defaultdict(list)
        for x in unseen:
            m = x["model"]
            if m == "q0" or x["cap"] != 256:
                continue
            k = cell(kind, x["role"], m)
            f = self.rates.get(k, self.rates[m])
            terms[x["shop"]].append(f[feature(m, x["billed"], x["chars"])])
        clean = 1.0
        for s, rows in terms.items():
            o = self.offers[s]
            p = self.posterior(o)
            # For one basket, condition on every component purchased at the shop.
            factor = [1.0] + [prod((1 - r) + r * row[j] for row in rows) for j in range(3) for r in RATES]
            clean *= sum(a * (1 - r) ** len(rows) for a, (_, r) in zip(p, TYPES)) / sum(
                a * b for a, b in zip(p, factor)
            )
            base = self.evidence.get(s) or prior(o["zone"], LEVEL[o["model"]])
            scaled = [a * b for a, b in zip(base, factor)]
            total = sum(scaled)
            self.evidence[s] = tuple(z / total for z in scaled)
            self.scores.pop(s, None)
        return clean

    def update(self, v):
        if not v["history"]:
            self.early = 1.0
        if self.invoices:
            if "previous" in v:
                prev = v["previous"]
                self.observe(prev["time"], prev["kind"], prev["receipts"])
            if v["receipts"]:
                self.early *= self.observe(v["time"], v["task"]["kind"], v["receipts"])
        for o in v["offers"]:
            s = o["shop"]
            changed = (o["scans"], o["flags"])
            if self.last.get(s) != changed:
                self.last[s] = changed
                self.scores.pop(s, None)
            self.offers[s] = o


class InvoiceBuyer(Planner):
    def __init__(self, name="invoice", weights=WEIGHTS, rates=FILE):
        super().__init__(BUYERS[name], weights)
        self.flag = name == "invoice_flag"
        self.beliefs = Beliefs(
            name not in ("invoice_prior", "invoice_private"),
            name not in ("invoice_prior", "invoice_public", "invoice_flag"),
            rates,
        )
        self.reconsider = self.beliefs.invoices and name != "invoice_later"

    def estimate(self, offer):
        if self.flag:
            return 0.5 if offer["flags"] else 1.0
        return self.beliefs.estimate(offer)

    def select(self, v):
        self.beliefs.update(v)
        if self.reconsider and v["receipts"] and all(r["cap"] == 256 for r in v["receipts"]):
            self.first_risk = self.beliefs.early
        return super().select(v)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deck", type=Path, default=DEFAULT)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = fit(read_deck(args.deck))
    args.output.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    print("Fitted", len(data), "billing distributions")
