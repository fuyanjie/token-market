"""Build the two public-tool control panels and the Qasper evidence delivery graph."""

import re

from market82.catalog import MODEL


from market82.parsing import missing


from trials.bank import caps, delivery

from trials.compile import task_features


from trials.paper import grade, fields, pick, offers, second, reachable, overlap


def parse(x, op, text, chosen):
    if op == "read":
        selected = pick(x, text)
        ans = ""
    elif op in ("skim", "solve"):
        selected = chosen
        ans = re.sub(r"^(?:answer|response):\s*", "", text.strip(), flags=re.I)
    else:
        ans, items = fields(text)
        available = x["passages"] if op == "direct" else x["full"]
        selected = [j if str(j) in available else -max(1, j) for j in items]
    valid = bool(selected) and all(i > 0 for i in selected) and (op == "read" or not missing(ans))
    signal = dict(
        chars=len(text),
        lines=len(text.strip().splitlines()),
        missing=missing(text),
        valid=valid,
        numbers=len(re.findall(r"\d+", text)),
        entries=len(selected),
    )
    return ans, selected, signal


def build(x, refs, bank, mixed):
    choices = {}
    nodes = []
    by = {}

    def add(r, chosen=None):
        key = r.role, r.prompt
        if key in by:
            return by[key]
        by[key] = len(nodes)
        node = dict(
            role=r.role,
            prompt=r.prompt,
            equal=r.equal,
            shown=[m for m in r.models if mixed or m.startswith("q")],
            inputs={},
            records={},
        )
        nodes.append(node)
        for m in MODEL:
            if not mixed and not m.startswith("q"):
                continue
            for b in caps(r, m):
                z = delivery(bank, r.prompt, m, b)
                variants = node["records"].setdefault(m, {})
                if str(z["cap"]) in variants:
                    continue
                node["inputs"][m] = z["inp"]
                text = z["output"]
                ans, sel, signal = parse(x, r.role, text, chosen)
                score = grade(ans, sel, refs) if r.role != "read" else {}
                row = dict(text=text, signal=signal, n=z["out"], native=z["cap"], score=score)
                if r.role == "read":
                    row["link"] = choices.setdefault(tuple(sel), len(choices))
                variants[str(z["cap"])] = row
        return by[key]

    first = {r.role: add(r, x["ranking"][:3] if r.role == "skim" else None) for r in offers(x)}
    edges = {}
    for limit, text, selected in reachable(x["id"], x, bank, mixed):
        successors = dict(solve=add(second(x, selected), selected)) if selected else {}
        edge = limit + ":" + str(choices[tuple(selected)])
        edges[edge] = dict(next=successors, evidence=max(overlap(selected, a["evidence"]) for a in refs))
    features = task_features(x)
    features["documents"] = len(x["full"])
    return dict(source=x["id"], task=features, question=x["q"], first=first, nodes=nodes, edges=edges)
