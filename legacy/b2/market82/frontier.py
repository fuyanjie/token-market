"""Offline strict-score ceilings. Uses full outcomes and relaxes all slot capacities."""

from collections import defaultdict
from dataclasses import replace
from itertools import product
from statistics import mean
import argparse
import json

from .engine import Job, schedule
from .fit import lookup
from .supply import Rules, market

# Points, actual bill, and minimum cash. All orders are honored in this relaxation.
ZERO = (0.0, 0.0, 0.0)
MENUS = ("one", "split", "repair", "all")
BUNDLE = ("patch", "amend", "rows")


def frontier(plans):
    """Drop a plan only if another earns at least as much with no larger bill or hold."""
    keep = []
    for u, p, h in sorted(set(plans), key=lambda r: (-r[0], r[1], r[2])):
        if not any(a <= p and b <= h for _, a, b in keep):
            keep.append((u, p, h))
    return keep


def supply(cfg, seat):
    shops, access = market(cfg)
    rates = defaultdict(list)
    for name, fee in access[seat].items():
        s = shops[name]
        rates[s.model].append((s.p * (1 + fee), s.o * (1 + fee)))
    return {
        m: [(p, o) for _, p, o in frontier((0, p, o) for p, o in pairs)] for m, pairs in rates.items()
    }


def lots(card, cfg, rates):
    """Keep the two prices together when a seller is cheap on only one meter."""

    def prices(node):
        cap = node["equal"] if cfg.limits == "equal" else 256
        for m in node["shown"]:
            if m in rates:
                z = lookup(node, m, cfg.limits)
                x = node["inputs"][m]
                for p, o in rates[m]:
                    yield z, p * x + o * z["n"], p * x + o * cap

    return [list(prices(node)) for node in card["nodes"]]


def parts(op, ids, quotes, base):
    # For optional additions, non-positive changes can be omitted in hindsight.
    # A wrong item would increase the F1 denominator at a non-negative price.
    curve = [ZERO]
    for i in ids:
        offers = [] if op == "rows" else [ZERO]
        for z, p, h in quotes[i]:
            s = z["score"]
            if op in BUNDLE:
                overlap = len(set(s["filled"]).intersection(base["ids"])) if op == "amend" else 0
                du = len(s["ids"]) - overlap
            elif op == "verify":
                du = s["delta"]
            elif op == "items":
                du = s["hits"]
            else:
                raise ValueError(op)
            if du > 0 or op == "rows":
                offers.append((du, p, h))
        choices = frontier(offers)
        curve = frontier((a + b, c + d, e + f) for a, c, e in curve for b, d, f in choices)
    for gain, paid, hold in curve:
        if op in BUNDLE:
            u = (len(base["ids"]) + gain) / 6
        elif op == "verify":
            u = 2 * (base["hits"] + gain) / (base["expected"] + base["offered"])
        elif gain:
            expected = quotes[ids[0]][0][0]["score"]["expected"]
            u = 2 * gain / (expected + gain)
        else:
            continue
        yield u, paid, hold


def choices(card, cfg, rates):
    q = lots(card, cfg, rates)
    one = [(card.get("local", {}).get("points", 0.0), 0.0, 0.0)]
    split, repair, both = [], [], []
    for op, ids in Job(0, 0, card).menu(cfg).items():
        if op == "rows":
            split.extend(parts(op, ids, q, {"ids": []}))
            continue
        is_split = op in ("fields", "read", "pair")
        target = split if is_split else one
        for bundle in product(*(q[i] for i in ids)):
            z, p, h = zip(*bundle)
            j = Job(0, 0, card)
            j.advance(op, z, cfg)
            paid = sum(p)
            hold = sum(h)
            for v in j.answers.values():
                target.append((v["points"], paid, hold))
            for tail, nodes in j.menu(cfg).items():
                # Replacing a whole answer with another whole answer cannot improve
                # beyond buying the selected answer immediately at the same price.
                if tail in ("plan", "direct"):
                    continue
                if tail in ("solve", "bulk"):
                    for r, c, w in q[nodes[0]]:
                        split.append((r["score"]["points"], paid + c, max(hold, paid + w)))
                    continue
                out = split if tail == "items" else both if is_split else repair
                for u, c, w in parts(tail, nodes, q, j.answers.get(op)):
                    out.append((u, paid + c, max(hold, paid + w)))
    a, b, c = map(frontier, (one, split, repair))
    return dict(one=a, split=frontier(a + b), repair=frontier(a + c), all=frontier(a + b + c + both))


def solve(series, cap, *, reserve=True):
    """Backward recurrence on exact observed bills, without discretizing money."""
    suffix = [(0.0, 0.0)]
    for plans in reversed(series):
        best = -1.0
        current = []
        candidates = [
            (max(h if reserve else p, p + cash), -(u + score))
            for u, p, h in plans
            for cash, score in suffix
            if p + cash <= cap + 1e-7
        ]
        for cash, negative in sorted(candidates):
            if cash > cap + 1e-7:
                break
            if -negative > best + 1e-12:
                current.append((cash, -negative))
                best = -negative
        suffix = current
    return suffix


def wallet(cards, cfg, seat, budgets, *, incumbent=False):
    rates = supply(cfg, seat)
    if incumbent:
        rates = {m: v for m, v in rates.items() if m.startswith("q")}
    tasks = [cards[i] for round_ in schedule(cards, cfg) for s, i in round_ if s == seat]
    menus = [choices(c, cfg, rates) for c in tasks]
    n = len(tasks)
    for name in MENUS:
        paths = [x[name] for x in menus]
        top = sum(max(a[0] for a in p) for p in paths)
        full = solve(paths, max(budgets) * n)
        pay = solve(paths, max(budgets) * n, reserve=False)
        for b in budgets:
            cash = n * b
            need, ceiling = next(t for t in reversed(full) if t[0] <= cash + 1e-7)
            settled = next(t[1] for t in reversed(pay) if t[0] <= cash + 1e-7)
            isolated = sum(max(u for u, p, h in plan if h <= b + 1e-7) for plan in paths)
            assert isolated <= ceiling + 1e-8
            assert ceiling <= settled + 1e-8 and settled <= top + 1e-8
            yield dict(
                seat=seat,
                menu=name,
                n=n,
                budget=b,
                ceiling=ceiling,
                liquid=need,
                isolated=isolated,
                pay_only=settled,
                no_budget=top,
            )


def main():
    from .dataio import panel, PANELS

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--panel", default="main", choices=tuple(k for k in ("main", "archived", "tables") if k in PANELS)
    )
    p.add_argument("--split", choices=("train", "develop"), default="develop")
    p.add_argument("--supply", choices=("qwen", "mixed"), default="mixed")
    p.add_argument("--limits", choices=("open", "equal"), default="open")
    p.add_argument("--budget", type=int, nargs="+", default=[200, 650])
    args = p.parse_args()
    cards = panel(args.panel, split=args.split)
    cfg = replace(Rules(), supply=args.supply, limits=args.limits, scenario="honest")
    rows = [r for s in range(6) for r in wallet(cards, cfg, s, args.budget)]
    for b, m in product(args.budget, MENUS):
        group = [x for x in rows if x["budget"] == b and x["menu"] == m]
        info = {
            k: mean(r[k] for r in group) for k in ("n", "ceiling", "isolated", "pay_only", "no_budget")
        }
        print(json.dumps(dict(budget=b, menu=m, **info)))


if __name__ == "__main__":
    main()
