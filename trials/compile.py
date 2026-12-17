"""Compile order graphs from actual replies into an offline evaluation deck."""

from collections import Counter

from copy import deepcopy

import re

from market82.catalog import MODEL, READ


from market82.parsing import norm, amount, parse_scaled, missing, date, compare, answer, mapping, packet

from trials.bank import caps, delivery

from trials.continue_orders import histories

from trials.orders import initial, follow, names, subreport

from trials.labels import score, factual


def task_features(x):
    q = x["q"]
    return dict(
        kind=x["kind"],
        words=len(q.split()),
        numbers=len(re.findall(r"\d+(?:\.\d+)?", q)),
        percentage=int(bool(re.search(r"percentage|percent|rate of|ratio|%", q, re.I))),
        grid_rows=len(x.get("grid", "").splitlines()),
        documents=len(x.get("docs", [])),
    )


def bundle_observation(role, text):
    """Structure visible on delivery. No access to the evaluator's reference or grades."""
    allowed = list(range(1, 7))
    if role == "left":
        allowed = allowed[:3]
    if role == "right":
        allowed = allowed[3:]
    if role.startswith("fix"):
        allowed = [int(role[3:])]
    if role.startswith("unit"):
        i = int(role[4:])
        allowed = [i]
        text = str(i) + " | " + text.strip()
    got, extra = packet(text, allowed)
    return dict(filled=sorted(got), format_errors=extra)


def signals(x, request, text):
    k = x["kind"]
    role = request.role
    s = answer(text)
    bad = missing(text)
    stat = dict(
        chars=len(text),
        numbers=len(re.findall(r"\d+(?:\.\d+)?", text)),
        missing=bad,
        lines=sum(int(bool(line.strip())) for line in text.splitlines()),
    )
    if k == "bundle":
        stat.update(bundle_observation(role, text))
    elif k == "wiki":
        if role in ("left", "right"):
            stat["dated"] = bool(date(text))
        else:
            stat["option"] = norm(s) in [norm(t) for t in x["films"]]
    elif role not in ("read", "left", "right"):
        if k == "tat":
            stat["valid"] = parse_scaled(s, role != "direct") is not None
        if k == "fin":
            stat["valid"] = s.casefold() in ("yes", "no") or amount(s, role != "direct") is not None
        if k == "fan" and not role.startswith("item"):
            stat["pairs"] = len(mapping(text)[0])
        if k == "mu":
            stat["quoted"] = bool(norm(s)) and (" " + norm(s) + " ") in (" " + norm(request.prompt) + " ")
    elif k == "fan":
        stat["items"] = len(names(text))
    return stat


def compile_card(x, ref, bank, mixed):
    nodes = []
    loc = {}
    numbers = {}
    stats = Counter()

    def token(s):
        if s not in numbers:
            numbers[s] = len(numbers)
        return numbers[s]

    def add(req, key=None):
        k = (req.role, req.prompt, req.equal)
        if k in loc:
            return loc[k]
        node = dict(
            role=req.role,
            equal=req.equal,
            prompt=req.prompt,
            shown=[m for m in req.models if mixed or m[0] == "q"],
            inputs={},
            records={},
        )
        loc[k] = len(nodes)
        nodes.append(node)
        for m in MODEL:
            if not (mixed or m[0] == "q"):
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
                node["inputs"][m] = z["inp"]
                text = z["output"]
                grade = score(x, ref, req.role, text, key=key)
                record = dict(
                    n=z["out"],
                    native=z["cap"],
                    text=text,
                    signal=signals(x, req, text),
                    score=grade,
                )
                if req.role in ("left", "right", "read"):
                    record["link"] = token(text)
                variants[str(z["cap"])] = record
                stats["native"] += 1
            stats["contracts"] += 1
        return loc[k]

    first = {r.role: add(r) for r in initial(x)}
    edges = {}
    if x["kind"] == "bundle":
        for i in range(1, 7):
            r = subreport(x, [i], f"fix{i}", 256)
            first[r.role] = add(r)
    else:
        for limit, values in histories(x, bank, READ if mixed else ("q4",)):
            key = limit + ":" + ",".join(str(token(text)) for text in values)
            nxt = {}
            labels = names(values[0]) if x["kind"] == "fan" else []
            for req in follow(x, values):
                attached = labels[int(req.role[4:])] if req.role.startswith("item") else None
                nxt[req.role] = add(req, attached)
            edge = dict(next=nxt, evidence=factual(x, ref, values))
            if x["kind"] == "wiki":
                pick = compare([date(v) for v in values], x["direction"])
                if pick is not None:
                    edge["executable"] = score(x, ref, "rule", x["films"][pick])
                    edge["choice"] = pick
            edges[key] = edge
    return dict(
        source=x["id"], task=task_features(x), question=x["q"], nodes=nodes, first=first, edges=edges
    ), stats


def projection(card):
    result = deepcopy(card)
    del result["question"], result["source"]
    for node in result["nodes"]:
        del node["prompt"]
        for variants in node["records"].values():
            for obj in variants.values():
                del obj["text"]
    for edge in result["edges"].values():
        edge.pop("evidence", None)
    return result
