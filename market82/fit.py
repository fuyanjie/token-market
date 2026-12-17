"""Empirical offers and continuation values, fitted only on the public training deck."""

from collections import defaultdict
from itertools import product
from statistics import mean
import json
from .catalog import SUBSTITUTE, HIGH, FINAL
from .context import from_card, ridge, center, scale, retry_values
from .engine import patch, bind
from .technology import typical

RATE = "P1"


def lookup(node, m, limits):
    limit = 256 if limits == "open" else node["equal"]
    full = node["records"][m]["256"]
    return node["records"][m][str(limit)] if full["n"] > limit else full


def condition(kind, receipts, rule):
    if kind == "paper":
        return "selected" if receipts[0].get("entries", 0) else "empty"
    if kind == "wiki":
        return "date" if rule else "unresolved"
    if kind == "fan":
        n = receipts[0].get("items", 0)
        return "none" if not n else "short" if n < 4 else "list"
    if kind == "mu":
        return "long" if receipts[0]["chars"] > 90 else "short"
    if kind in ("tat", "fin"):
        return "numeric" if sum(x["numbers"] for x in receipts) >= 2 else "sparse"
    return "all"


def stage_one(card, mixed):
    first = card["first"]
    for action, keys in [
        ("direct", ["direct"]),
        ("plan", ["plan"]),
        ("events", ["events"]),
        ("fields", ["shots", "fouls"]),
        ("fields", ["attributesA", "attributesB"]),
        ("skim", ["skim"]),
        ("read", ["read"]),
        ("pair", ["left", "right"]),
    ]:
        if keys[0] not in first:
            continue
        nodes = [card["nodes"][first[k]] for k in keys]
        choices = [[m for m in node["shown"] if mixed or m.startswith("q")] for node in nodes]
        for ms in product(*choices):
            yield action, nodes, ms


def mean_price(node, m, obs):
    p, o = typical(m, RATE)
    return p * node["inputs"][m] + o * obs["n"]


def options(card, limits, mixed):
    """Enumerate feasible templates, including zero credit after an empty list."""
    kind = card["task"]["kind"]
    for op, nodes, ms in stage_one(card, mixed):
        first = [lookup(n, m, limits) for n, m in zip(nodes, ms)]
        gross = sum(mean_price(n, m, z) for n, m, z in zip(nodes, ms, first))
        entries = [(n["role"], m, z["n"]) for n, m, z in zip(nodes, ms, first)]
        head = (op, ms)
        if op not in ("pair", "read", "fields"):
            yield head, ("", ""), entries, "all", first[0]["score"], gross, []
            continue
        if kind == "bundle":
            yield head, ("", ""), entries, "all", patch([z["score"] for z in first]), gross, []
            continue
        refs = ",".join(str(z["link"]) for z in first)
        edge = card["edges"][("fields/" if op == "fields" else "") + limits + ":" + refs]
        state = condition(kind, [z["signal"] for z in first], "executable" in edge)
        if kind in ("live", "sql", "tanq"):
            yield head, ("rule", ""), entries, state, edge["executable"], gross, []
            continue
        if kind == "wiki":
            yield (
                head,
                ("rule", ""),
                entries,
                state,
                edge.get("executable", dict(y=0, points=0)),
                gross,
                [],
            )
        if kind == "fan":
            tails = [(op, m) for op in ("items", "bulk") for m in (HIGH if mixed else ("q9",))]
        else:
            tails = [("solve", m) for m in (FINAL if mixed else ("q4", "q9"))]
        for name, m in tails:
            lots = [
                card["nodes"][n]
                for k, n in edge["next"].items()
                if k == name or (k.startswith("item") and name == "items")
            ]
            deliveries = [lookup(n, m, limits) for n in lots]
            info = [
                (n["inputs"][m], v["n"], n["equal"] if limits == "equal" else 256)
                for n, v in zip(lots, deliveries)
            ]
            if not deliveries:
                s = dict(y=0, points=0)
            elif name == "items":
                s = bind([v["score"] for v in deliveries])
            else:
                s = deliveries[0]["score"]
            yield head, (name, m), entries, state, s, gross, info


def training_nodes(card, mixed):
    """Price continuations from first-stage families present in the training market."""
    if mixed or "ll" not in card["nodes"][0]["shown"]:
        return card["nodes"]
    first = card["first"]
    keep = set(first.values())
    direct = card["nodes"][first["direct"]]
    for m, variants in direct["records"].items():
        if m.startswith("q"):
            for record in variants.values():
                if "verify" in record:
                    keep.update(card["edges"]["verify/open:" + str(record["verify"])]["next"].values())
    roles = ["read"] if "read" in first else ["left", "right"] if "left" in first else []
    if roles and any(e["next"] for e in card["edges"].values()):
        for limit in ("open", "equal"):
            links = []
            for k in roles:
                node = card["nodes"][first[k]]
                cap = 256 if limit == "open" else node["equal"]
                variants = set()
                for m in node["shown"]:
                    if not m.startswith("q"):
                        continue
                    for a, b in ((m, cap), (m, min(128, cap)), (m, min(48, cap)), (SUBSTITUTE[m], cap)):
                        rows = node["records"][a]
                        variants.add(rows.get(str(b), rows["256"])["link"])
                links.append(variants)
            for path in product(*links):
                key = limit + ":" + ",".join(map(str, path))
                keep.update(card["edges"][key]["next"].values())
    return [card["nodes"][i] for i in sorted(keep)]


def fit(cards, limits, mixed):
    contexts = defaultdict(list)
    routes = defaultdict(list)
    lengths = defaultdict(list)
    fixes = defaultdict(list)
    for card in cards:
        kind = card["task"]["kind"]
        contexts[kind].append(from_card(card))
        for head, tail, entries, state, result, base, extra in options(card, limits, mixed):
            price = base
            if extra:
                p, o = typical(tail[1], RATE)
                price += sum(x * p + y * o for x, y, cap in extra)
            routes[kind, head, tail].append(
                (
                    state,
                    result["y"],
                    result["points"],
                    price,
                    len(entries) + len(extra),
                    len(result.get("filled", ())),
                    extra,
                )
            )
        if "local" in card:
            loc = card["local"]
            routes[kind, ("local", ()), ("", "")].append(("all", loc["y"], loc["points"], 0.0, 0, 0, []))
        for node in training_nodes(card, mixed):
            for m in node["shown"]:
                if not mixed and not m.startswith("q"):
                    continue
                z = lookup(node, m, limits)
                role = node["role"].rstrip("0123456789")
                lengths[kind, role, m].append(z["n"])
                if role == "fix":
                    fixes[node["role"], m].append(z["score"]["points"])
    info = {k: center(X) for k, X in contexts.items()}
    design = {k: [scale(x, info[k]) for x in X] for k, X in contexts.items()}
    fits = defaultdict(list)
    for (kind, (name, ms), (tail, last)), samples in sorted(routes.items()):
        n = len(samples)

        def est(rows):
            return [mean(row[i] for row in rows) for i in (1, 2)]

        total = est(samples)
        levels = {}
        for state in sorted({row[0] for row in samples}):
            rows = [row for row in samples if row[0] == state]
            levels[state] = [(a * len(rows) + b * 6) / (len(rows) + 6) for a, b in zip(est(rows), total)]
        exp = [mean(sum(z[j] for z in row[-1]) for row in samples) for j in range(3)]
        assert len(design[kind]) == n
        coefficients = ridge(design[kind], [z[2] - total[1] for z in samples])
        fits[kind].append(
            dict(
                coef=coefficients,
                op=name,
                models=ms,
                scores=[z[2] for z in samples] if name == "local" else [],
                tail=tail,
                last=last,
                n=n,
                mean=total,
                filled=mean(row[5] for row in samples),
                cond=levels,
                price=mean(row[3] for row in samples),
                nlegs=mean(row[4] for row in samples),
                future=exp,
            )
        )
    from .recourse import train_scenarios
    from .routers import training_pairs, escalation

    extra = {"pairs": training_pairs(fits, design, routes)}
    if limits == "open":
        extra["escalate"] = escalation(cards)
    if limits == "open" and any(
        c["task"]["kind"] == "fan" and any(s.startswith("verify/") for s in c["edges"]) for c in cards
    ):
        from .checks import learn

        extra["checks"] = learn(cards, mixed)
    if any("unit1" in card["first"] for card in cards):
        from .rows import learn

        extra["rows"] = learn(cards, limits, mixed)
    return dict(
        **extra,
        context=info,
        recourse=train_scenarios(cards, limits, mixed, paired=True),
        retry=retry_values(cards, mixed) if limits == "open" else {},
        horizon=len(cards) // 6,
        arms=dict(fits),
        lengths={"/".join(k): mean(v) for k, v in lengths.items()},
        fixes={"/".join(k): mean(v) for k, v in fixes.items()},
    )


def train(cards, output, *, history=None, extensions=None):
    from pathlib import Path

    mixed = "ll" in cards[0]["nodes"][0]["shown"]
    limits = ["open"] if cards[0].get("panel") else ["open", "equal"]
    result = {}
    for mode in limits:
        for use in [False, True] if mixed else [False]:
            result[mode + ("-mixed" if use else "-qwen")] = fit(cards, mode, use)
    if len(cards) == 192:
        core = [c for c in cards if c["task"]["kind"] not in ("live", "sql")]
        for key in list(result):
            result["core-" + key] = fit(core, key.split("-")[0], key.endswith("-mixed"))
    if extensions:
        for tag, cohort in extensions.items():
            for mode in limits:
                for use in [False, True] if mixed else [False]:
                    result[tag + "-" + mode + ("-mixed" if use else "-qwen")] = fit(cohort, mode, use)
    if history:
        for tag, cohort in history.items():
            result[tag] = fit(cohort, "open", False)
            result[tag]["horizon"] = 24
    Path(output).write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return result


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    from .dataio import historical_training, read_deck, DEFAULT, installed

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("--deck", type=Path, default=DEFAULT)
    ap.add_argument("--history", type=Path, help="Directory containing all six historical training files")
    ap.add_argument("--extensions", type=Path, help="Directory with the extended training panels")
    opts = ap.parse_args()
    extensions = (
        {k: read_deck(opts.extensions / f"{k}.jsonl.gz") for k in installed(opts.extensions)}
        if opts.extensions
        else None
    )
    history = historical_training(opts.history) if opts.history else None
    train(read_deck(opts.deck), opts.output, history=history, extensions=extensions)
