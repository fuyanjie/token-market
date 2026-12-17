"""Six native questions on one statement. The caller already knows the requested row."""

from market82.catalog import FINAL, MODEL


from market82.parsing import missing

from trials.orders import Request, body, SCALE

from trials.bank import caps, delivery


from trials.labels import score
from trials.compile import bundle_observation


def isolated(x, i):
    task = (
        "Use only the supplied evidence. Answer the one question below. "
        "Return exactly one line in the form answer | scale. Do not give a question number or explanation. "
        "Separate multiple spans with ~ and copy spans exactly. Use a bare number for a computed value. "
        "Use UNKNOWN if needed. " + SCALE
    )
    return Request(
        "unit" + str(i),
        task + "\n\n" + body(x) + "\n\nQuestion: " + x["qs"][i - 1] + "\nAnswer:",
        FINAL,
        43 if i <= 4 else 42,
    )


def compile_units(x, refs, bank, mixed, card):
    from market82.rows import category

    card["task"]["rows"] = [category(q) for q in x["qs"]]
    for i in range(1, 7):
        r = isolated(x, i)
        node = dict(
            role=r.role,
            prompt=r.prompt,
            equal=r.equal,
            shown=[m for m in r.models if mixed or m[0] == "q"],
            inputs={},
            records={},
        )
        card["first"][r.role] = len(card["nodes"])
        card["nodes"].append(node)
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
                grade = score(x, refs, "fix" + str(i), str(i) + " | " + text.strip())
                sig = dict(
                    **bundle_observation(r.role, text),
                    missing=missing(text),
                    chars=len(text),
                )
                variants[str(z["cap"])] = dict(
                    text=text, signal=sig, n=z["out"], native=z["cap"], score=grade
                )
