"""Bind the document and column partitions to the same underlying table."""

from itertools import product

from market82.catalog import MODEL

from market82.tables import parse, grade

from trials.tanq_orders import orders, columns, COLUMN

from trials.tanq_local import local

from trials.compile import signals, task_features

from trials.bank import caps, delivery


def compile_table(x, truth, bank, mixed):
    nodes = []
    first = {}
    links = {}
    families = [m for m in MODEL if mixed or m[0] == "q"]
    for req in orders(x):
        role = req.role
        first[role] = len(nodes)
        node = dict(
            role=role,
            equal=req.equal,
            prompt=req.prompt,
            shown=[m for m in req.models if m in families],
            inputs={},
            records={},
        )
        nodes.append(node)
        shard = role in (*COLUMN, "left", "right")
        by_text = {}
        if shard:
            links[role] = {}
        for m in families:
            for limit in caps(req, m):
                z = delivery(bank, req.prompt, m, limit)
                variants = node["records"].setdefault(m, {})
                cap = str(z["cap"])
                if cap in variants:
                    continue
                text = z["output"]
                node["inputs"][m] = z["inp"]
                t = parse(text, columns(x, role))
                signal = signals(x, req, text)
                signal.update(t.signals())
                r = dict(
                    n=z["out"],
                    native=z["cap"],
                    text=text,
                    signal=signal,
                    score={} if shard else grade(t, truth),
                )
                if shard:
                    r["link"] = by_text.setdefault(text, len(by_text))
                    links[role][r["link"]] = (z["out"], t)
                variants[cap] = r
    edges = {}
    for limit in ("equal", "open"):
        for prefix, (a, b) in (("", ("left", "right")), ("fields/", COLUMN)):
            for (i, (n, left)), (j, (k, right)) in product(links[a].items(), links[b].items()):
                if limit == "equal" and max(n, k) > 128:
                    continue
                edges[f"{prefix}{limit}:{i},{j}"] = dict(next={}, executable=grade(left + right, truth))
    task = task_features(x)
    task["columns"] = len(x["attributes"])
    return dict(
        source=x["id"],
        task=task,
        question=x["q"],
        local=grade(local(x), truth),
        nodes=nodes,
        first=first,
        edges=edges,
    )
