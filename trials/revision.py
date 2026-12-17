"""Purchase corrections to named draft entries without exposing reference keys."""

import re


from market82.catalog import HIGH, MODEL

from market82.parsing import mapping, missing, plain

from trials.bank import delivery, caps

from trials.orders import Request


def bids(x, text):
    rows, _ = mapping(text)
    results = []
    for key, candidates in rows.items():
        if len(candidates) != 1:
            continue
        val = candidates[0]
        body = (
            "Check the draft value for one named item. Use your own knowledge. Return the value alone, "
            "correcting it if necessary. Give only UNKNOWN if you cannot tell."
            "\n\nQuestion: "
            + x["q"]
            + "\nItem: "
            + key
            + "\nDraft value: "
            + (val or "UNKNOWN")
            + "\nValue:"
        )
        results.append((key, val, Request("verify" + str(len(results) + 1), body, HIGH, 256)))
        if len(results) == 7:
            break
    return results


def tag(val):
    if missing(val):
        return "missing"
    if re.search(r"\d", val):
        return "numeric"
    return "text"


def effects(key, old, new, truth):
    valid = not missing(new)
    value = plain(new) if valid else old
    was = key in truth and truth[key] == old
    corrected = key in truth and truth[key] == value
    return int(corrected) - int(was), int(value != old)


def attach(card, x, refs, bank, mixed):
    truth = {plain(k): plain(v) for k, v in refs.items()}
    seen = {}
    nodes = {}
    direct = card["nodes"][card["first"]["direct"]]

    def new(key, val, req):
        if (req.role, req.prompt) in nodes:
            return nodes[req.role, req.prompt]
        models = [m for m in HIGH if mixed or m.startswith("q")]
        index = len(card["nodes"])
        node = dict(
            role=req.role,
            prompt=req.prompt,
            shown=models,
            equal=256,
            inputs={},
            records={},
            draft=tag(val),
        )
        nodes[req.role, req.prompt] = index
        card["nodes"].append(node)
        for m in MODEL:
            if not mixed and not m.startswith("q"):
                continue
            for cap in caps(req, m):
                z = delivery(bank, req.prompt, m, cap)
                variants = node["records"].setdefault(m, {})
                if str(z["cap"]) in variants:
                    continue
                node["inputs"][m] = z["inp"]
                text = z["output"]
                delta, _ = effects(key, val, text, truth)
                signal = dict(missing=missing(text), chars=len(text))
                variants[str(z["cap"])] = dict(
                    n=z["out"], text=text, native=z["cap"], signal=signal, score=dict(delta=delta)
                )
        return index

    for records in direct["records"].values():
        for r in records.values():
            text = r["text"]
            if text not in seen:
                token = len(seen)
                seen[text] = token
                nxt = {order.role: new(key, old, order) for key, old, order in bids(x, text)}
                card["edges"]["verify/open:" + str(token)] = {"next": nxt}
            r["verify"] = seen[text]
