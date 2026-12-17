"""Derive train-only priors without the named entrant(s) or their follow-up texts.
Templates borrow the Q9 prior exactly when the alternative service has no history.
The projection is used solely inside fit, never as supplier data or as a deck.
"""

from __future__ import annotations
from . import fit, invoice
from .planning import Planner
from .catalog import ALL
from collections import Counter
from pathlib import Path
import json

HOLDOUT = {"new_ds": ("ds",), "new_gl": ("gl",), "new_pair": ("ds", "gl")}


def history(c, unseen):
    assert set(unseen) <= {"ds", "gl"}
    nodes = c["nodes"]
    first = nodes[c["first"]["direct"]]
    # Only FanOut has a further paid order based on top-tier output.
    for key in ("left", "right", "read"):
        i = c["first"].get(key)
        if i is not None and c["task"]["kind"] not in ("bundle", "live", "sql", "tanq"):
            assert set(nodes[i]["records"]).isdisjoint(unseen)
    keep_roots = {
        z["verify"]
        for m, d in first["records"].items()
        if m not in unseen
        for z in d.values()
        if "verify" in z
    }
    edges = {
        k: e
        for k, e in c["edges"].items()
        if not k.startswith("verify/") or int(k.split(":")[1]) in keep_roots
    }
    active = {i for edge in edges.values() for i in edge["next"].values()}

    def mask(node, j):
        if node["role"].startswith("verify") and j not in active:
            # Stable indices, unreachable continuation with no measurable content.
            return dict(role="redacted", shown=[], records={}, inputs={})

        def project(rows):
            if set(rows).isdisjoint(unseen):
                return rows
            return {m: rows["q9"] if m in unseen else rows[m] for m in rows}

        z = dict(node, records=project(node["records"]), inputs=project(node["inputs"]))
        for m in unseen:
            if m in z["records"]:
                assert z["records"][m] is node["records"]["q9"]
        return z

    cleaned = [mask(n, j) for j, n in enumerate(nodes)]
    if c["task"]["kind"] in ("live", "sql", "tanq"):
        sets = {}
        for role in ("left", "right", "shots", "fouls", "attributesA", "attributesB"):
            if role in c["first"]:
                sets[role] = {
                    str(v["link"])
                    for dd in cleaned[c["first"][role]]["records"].values()
                    for v in dd.values()
                }

        def use(k):
            a, b = ("left", "right")
            if k.startswith("fields/"):
                a, b = ("shots", "fouls") if "shots" in sets else ("attributesA", "attributesB")
            x, y = k.split(":")[1].split(",")
            return x in sets[a] and y in sets[b]

        edges = {k: e for k, e in edges.items() if use(k)}
    return dict(c, edges=edges, nodes=cleaned)


def refit(train, root, scope, recipe):
    root = Path(root)
    before = fit.RATE
    if recipe == "P0":
        tariff = "P0"
        source = train
    else:
        tariff = "P1"
        assert scope == "b2" and recipe in HOLDOUT
        source = [history(c, HOLDOUT[recipe]) for c in train]
    assert len(source) == 240
    try:
        fit.RATE = tariff
        d = fit.train(source, root / f"policy-{scope}-{recipe}.json")
        rates = invoice.fit(source)
        (root / f"invoice-{scope}-{recipe}.json").write_text(json.dumps(rates, separators=(",", ":")))
    finally:
        fit.RATE = before
    for m in HOLDOUT.get(recipe, ()):
        assert rates[m] == rates["q9"]
        for f in ("open-mixed", "equal-mixed"):
            for kind, plans in d[f]["arms"].items():
                means = {p["models"][0]: p["mean"] for p in plans if p["op"] == "direct"}
                assert set(means) == set(ALL) and means[m] == means["q9"]
    return d


class Delayed(Planner):
    """A frozen one-order prior plus delayed per-model residual shrinkage."""

    def __init__(self, weights, learn=True):
        super().__init__("adaptive_one", weights)
        self.learn = learn
        self.pending = {}
        self.totals = Counter()
        self.exposures = Counter()
        self.records = {}

    def predict(self, r, conditional=None):
        prior = super().predict(r, conditional)
        if self.learn and r["op"] != "local":
            m = r["models"][0]
            return min(1.0, max(0.0, prior + self.totals[m] / (6 + self.exposures[m])))
        return prior

    def select(self, v):
        if not v["history"]:
            for item in v["feedback"]:
                assert item["time"] < v["time"]
                if item["time"] in self.pending:
                    m, q = self.pending.pop(item["time"])
                    self.totals[m] += item["points"] - q
                    self.exposures[m] += 1
        out = super().select(v)
        if not v["history"] and "buy" in out:
            m = self.selected["models"][0]
            self.pending[v["time"]] = m, super().predict(self.selected)
            self.records[v["time"]] = (
                m,
                self.predict(self.selected),
                self.exposures[m],
                sum(self.exposures.values()),
            )
        return out
