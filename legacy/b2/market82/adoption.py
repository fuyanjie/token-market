"""Measure unilateral gains and externalities for every subset of six adopting buyers."""

import argparse
from contextlib import ExitStack
from dataclasses import replace
import json
from math import comb, isclose
from pathlib import Path
from statistics import fmean
from .buyers import buyer
from .client import External
from .dataio import panel, PANELS
from .engine import Market, SEATS
from .evaluate import layouts, write
from .summary import summarize
from .supply import Rules, TREATMENTS
from .planning import WEIGHTS

MEASURES = (
    "UG",
    "G",
    "U",
    "UD",
    "Y",
    "paid",
    "orders",
    "answered",
    "breaches",
    "local_U",
    "closed_split",
)
FULL = (1 << SEATS) - 1


def run_profile(cards, cfg, policies, weights=WEIGHTS):
    with ExitStack() as stack:
        agents = [
            stack.enter_context(External(p)) if isinstance(p, Path) else buyer(p, weights=weights)
            for p in policies
        ]
        env = Market(cards, cfg)
        customers, orders = env.run(agents)
    for seat in range(SEATS):
        score = summarize(customers, orders, seat)
        score["UG"] = sum(r["clean_points"] for r in customers if r["seat"] == seat)
        yield dict(seat=seat, **{k: score[k] for k in MEASURES})


def outcomes(cards, cfg, base, alternative, weights=WEIGHTS):
    for subset in range(FULL + 1):
        chosen = [alternative if subset & (1 << s) else base for s in range(SEATS)]
        for row in run_profile(cards, cfg, chosen, weights):
            yield dict(subset=subset, **row)


def effects(records):
    scores = {(r["subset"], r["seat"]): r for r in records}
    assert len(scores) == (FULL + 1) * SEATS
    totals = {
        n: {k: sum(scores[n, s][k] for s in range(SEATS)) for k in MEASURES} for n in range(FULL + 1)
    }
    for n in range(FULL):
        for s in range(SEATS):
            if n & (1 << s):
                continue
            other = n | (1 << s)
            row = dict(others=n.bit_count(), seat=s, subset=n)
            for k in MEASURES:
                own = scores[other, s][k] - scores[n, s][k]
                total = totals[other][k] - totals[n][k]
                row.update({k: own, "peers_" + k: total - own, "total_" + k: total})
            yield row


def changes(records):
    items = list(effects(records))
    rows = []
    for j in range(SEATS):
        group = [r for r in items if r["others"] == j]
        assert len(group) == SEATS * comb(SEATS - 1, j)
        row = dict(others=j, comparisons=len(group))
        row.update(
            {k: fmean(t[k] for t in group) for k in group[0] if k not in ("others", "seat", "subset")}
        )
        row["private_win"] = fmean(t["UG"] > 1e-9 for t in group)
        row["peer_loss"] = fmean(t["peers_UG"] < -1e-9 for t in group)
        row["conflict"] = fmean(t["UG"] > 1e-9 and t["total_UG"] < -1e-9 for t in group)
        rows.append(row)
    for k in MEASURES:
        both = sum(r[k] for r in records if r["subset"] == FULL) - sum(
            r[k] for r in records if r["subset"] == 0
        )
        assert isclose(sum(r["total_" + k] for r in rows), both, abs_tol=1e-6)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base")
    p.add_argument("alternative")
    p.add_argument(
        "--panel", choices=[name for name in PANELS if name not in ("raw", "given")], default="main"
    )
    p.add_argument("--split", choices=("train", "develop"), default="develop")
    p.add_argument("--scenario", choices=tuple(TREATMENTS), default="joint")
    p.add_argument("--supply", choices=("mixed", "qwen", "balanced"))
    p.add_argument("--capacity", type=int, default=2)
    p.add_argument("--seed", type=int, default=751309)
    p.add_argument("--layouts", type=int, default=1)
    p.add_argument("--budget", type=int, default=650)
    p.add_argument("--limits", choices=("open", "equal"), default="open")
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    cards = panel(a.panel, split=a.split)
    if a.layouts < 1:
        p.error("Use at least one layout")
    mixed = "ll" in cards[0]["nodes"][0]["shown"]
    s = a.supply or ("balanced" if mixed else "qwen")
    scopes = range(12 if s == "balanced" else 1)
    supply = "mixed" if s == "balanced" else s
    anchor = Rules(
        scenario=a.scenario,
        limits=a.limits,
        budget=a.budget,
        capacity=a.capacity,
        supply=supply,
        pilot=not mixed,
        seconds=6.4,
        queue=0.5,
        quantum=0.75,
    )
    methods = [
        Path(v) if v.endswith(".py") or (Path(v) / "buyer.py").is_file() else v
        for v in (a.base, a.alternative)
    ]
    records = []
    curves = []
    for idx, cfg in enumerate(layouts(anchor, a.seed, a.layouts)):
        for cycle in scopes:
            rows = [
                dict(block=idx, supply=cycle, **entry)
                for entry in outcomes(cards, replace(cfg, cycle=cycle), *methods)
            ]
            records.extend(rows)
            curves.extend(dict(block=idx, supply=cycle, **r) for r in changes(rows))
    means = []
    for t in range(SEATS):
        selected = [r for r in curves if r["others"] == t]
        avg = dict(
            others=t,
            **{
                k: fmean(e[k] for e in selected)
                for k in curves[0]
                if k not in ("others", "supply", "block")
            },
        )
        means.append(avg)
        print(
            json.dumps(
                {k: round(avg[k], 6) for k in ("others", "UG", "peers_UG", "total_UG", "conflict")}
            )
        )
    if a.output:
        a.output.mkdir(parents=True, exist_ok=True)
        write(a.output / "profiles.csv", records)
        write(a.output / "changes.csv", curves)
        write(a.output / "mean.csv", means)
        (a.output / "scope.json").write_text(
            json.dumps(dict(vars(a), placements=scopes, parents=len(cards)), default=str, indent=2)
        )


if __name__ == "__main__":
    main()
