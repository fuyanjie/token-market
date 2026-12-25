"""Build paid table and match offers. Combinations are deterministic sums or unions."""

from collections import Counter

from itertools import product


from market82.catalog import MODEL


from trials.extension import requests, parse_rows, score_pair, measure, rules, live_grade

from trials.events import FIELDS, candidates, extra_requests, parse, updated

from trials.compile import task_features, signals

from trials.bank import caps, delivery


def compile_extra(x, ref, bank, mixed):
    nodes = []
    first = {}
    facts = {}
    stats = Counter()
    offers = list(requests(x))
    local = {}
    if x["kind"] == "live":
        offers.extend(extra_requests(x))
        base = rules(x["text"])
        local["local"] = live_grade(base, ref)
    for req in offers:
        first[req.role] = len(nodes)
        shard = req.role in ("left", "right", "shots", "fouls")
        if req.role in FIELDS:
            allowed = candidates(x, req.role)
        node = dict(
            role=req.role,
            equal=req.equal,
            prompt=req.prompt,
            shown=[m for m in req.models if mixed or m[0] == "q"],
            inputs={},
            records={},
        )
        nodes.append(node)
        for m in MODEL:
            if not mixed and not m.startswith("q"):
                continue
            bounds = caps(req, m)
            if not bounds:
                continue
            variants = {}
            node["records"][m] = variants
            for bound in bounds:
                z = delivery(bank, req.prompt, m, bound)
                if str(z["cap"]) in variants:
                    continue
                text = z["output"]
                node["inputs"][m] = z["inp"]
                if req.role in FIELDS:
                    marks = parse(text, req.role, allowed)
                    grade = live_grade(updated(base, marks), ref) if not shard else {}
                else:
                    grade = {} if shard else measure(x, [(req.role, text)], ref)
                signal = signals(x, req, text)
                if req.role in FIELDS:
                    observed = len(marks)
                    extra = len(FIELDS[req.role]) - observed
                elif x["kind"] == "live":
                    cells, extra = score_pair(text)
                    observed = 16 - cells.count(None)
                else:
                    rows, extra = parse_rows(x, text, req.role)
                    observed = len(rows)
                signal.update(
                    valid=bool(not extra and (observed == 16 if x["kind"] == "live" else text.strip())),
                    entries=observed,
                    format_errors=extra,
                )
                if req.role in FIELDS:
                    signal["valid"] = not extra
                record = dict(n=z["out"], native=z["cap"], text=text, signal=signal, score=grade)
                if shard:
                    texts = facts.setdefault(req.role, {})
                    record["link"] = texts.setdefault(text, len(texts))
                variants[str(z["cap"])] = record
                stats["native"] += 1
            stats["contracts"] += 1
    edges = {}
    for limit in ("open", "equal"):
        links = {}
        for name in ("left", "right"):
            node = nodes[first[name]]
            links[name] = {}
            for m, vars in node["records"].items():
                for cap, row in vars.items():
                    if limit == "equal" and row["n"] > 128:
                        continue
                    links[name][row["link"]] = row["text"]
        for i, j in product(links["left"], links["right"]):
            result = measure(x, [("left", links["left"][i]), ("right", links["right"][j])], ref)
            edges[f"{limit}:{i},{j}"] = dict(next={}, executable=result)
    if x["kind"] == "live":
        for limit in ("open", "equal"):
            links = {}
            for name in ("shots", "fouls"):
                allowed = candidates(x, name)
                links[name] = {}
                for variants in nodes[first[name]]["records"].values():
                    for row in variants.values():
                        if limit == "equal" and row["n"] > 128:
                            continue
                        links[name][row["link"]] = parse(row["text"], name, allowed)
            for i, j in product(links["shots"], links["fouls"]):
                result = live_grade(updated(base, links["shots"][i] | links["fouls"][j]), ref)
                edges[f"fields/{limit}:{i},{j}"] = dict(next={}, executable=result)
    attr = task_features(x)
    attr["grid_rows"] = len(x.get("rows", []))
    if x["kind"] == "live":
        attr.update(documents=1, words=len(x["text"].split()))
    return dict(
        source=x["id"], task=attr, question=x["q"], nodes=nodes, first=first, edges=edges, **local
    ), stats
