"""Compose orders from the customer's documents and paid records only."""

from collections import Counter

from dataclasses import dataclass

import math

import re

from market82.catalog import ALL, FINAL, HIGH, READ

from market82.parsing import plain

from trials.archive import lookup


@dataclass(frozen=True)
class Request:
    role: str
    prompt: str
    models: tuple
    equal: int = 256


def terms(s):
    return re.findall(r"\w+", s.lower())


def bm25(docs, q, k):
    bags = [Counter(terms(d)) for d in docs]
    df = Counter(t for b in bags for t in b)
    avg = sum(sum(b.values()) for b in bags) / len(bags)
    tokens = sorted(set(terms(q)))

    def score(i):
        b = bags[i]
        scale = 1.2 * (0.25 + 0.75 * sum(b.values()) / max(1, avg))
        return sum(
            math.log(1 + (len(bags) - df[t] + 0.5) / (df[t] + 0.5)) * b[t] * 2.2 / (b[t] + scale)
            for t in tokens
            if t in b
        )

    return sorted(range(len(docs)), key=lambda i: -score(i))[:k]


def lines(docs):
    return "\n\n".join(docs)


def body(x):
    return "Table:\n" + x["grid"] + "\n\nNotes:\n" + x["notes"]


def report(text):
    return " ".join(text.strip().split())


def names(text):
    result = []
    for line in text.splitlines():
        name = re.sub(r"^(?:[-*•]|\d+[.)])\s*", "", line.strip()).strip(' *"')
        if not name or name.lower() in ("unknown", "none", "n/a"):
            continue
        if plain(name) and plain(name) not in [plain(t) for t in result]:
            result.append(name)
    return result[:7]


def evidence(x):
    k = x["kind"]
    if k == "mu":
        ids = bm25(x["docs"], x["q"], 8)
        return lines([x["docs"][i] for i in sorted(ids)])
    if k in ("wiki", "fan"):
        return lines(x["docs"])
    return body(x)


SCALE = "Use the scale word percent, thousand, million, billion or none. Use 15 | percent for 15%, not 0.15 | percent."

CALC = (
    "Give just one arithmetic expression using the source numbers, parentheses and + - * / . "
    "A calculator will evaluate it. No commentary, equals sign, variables or thousands separators."
)

BUNDLE = (
    "Return one line for each requested number in the form number | answer | scale. Use ~ to separate multiple spans. "
    "Copy spans exactly. Use a bare number for a computed value. Use UNKNOWN if needed. " + SCALE
)

MAP = "Give one line per item as name: value. Keep the names as written and give only the short value. Use UNKNOWN when needed."

CLOSE = "Read the supplied reports. They can contain mistakes. Answer the original question using the reports."


def financial(k, formula):
    if k == "tat":
        form = (
            CALC + " Add a vertical bar and a scale after the expression."
            if formula
            else "Give only the final number and scale separated by a vertical bar."
        )
        return form + " " + SCALE
    if formula:
        return (
            CALC
            + " Represent a percentage as a decimal fraction. For a yes/no question answer yes or no."
        )
    return "Give only the final value, with % for a percentage, or yes/no. Do not give units or an explanation."


def whole(x, plan=False):
    k = x["kind"]
    q = x["q"]
    if k == "fan" and x.get("question_only"):
        goal = "Answer from your own knowledge. "
        if plan:
            goal += "Identify the complete list before you look up each value. "
        return goal + MAP + "\n\nQuestion:\n" + q + "\nAnswer:"
    goal = "Use only the supplied evidence. "
    if k in ("mu", "wiki"):
        if k == "wiki":
            goal += "Return the exact film title from the choices. "
        else:
            goal += "Return the shortest correct answer. "
        if plan:
            goal += "Write one short line of supporting facts, then a separate last line starting with FINAL: followed by the answer."
        else:
            goal += "Give only the answer."
    elif k in ("tat", "fin"):
        goal += financial(k, plan)
    elif k == "fan":
        if plan:
            goal += "Identify the complete list before you look up each value. "
        goal += MAP
    else:
        if plan:
            goal += "Check signs, fiscal years and scales before reporting all rows. "
        goal += BUNDLE
    return goal + "\n\n" + evidence(x) + "\n\nQuestion:\n" + q + "\nAnswer:"


def part(x, idx):
    k = x["kind"]
    name = ("left", "right")[idx]
    if k == "wiki":
        q = (
            "For the film "
            + x["films"][idx]
            + ", identify its director and the director's "
            + x["date"]
            + " date. "
            "Return only one line: director name | YYYY-MM-DD. Use a year if the exact date is unavailable, UNKNOWN if missing."
        )
        return Request(
            name, "Read the following passages.\n\n" + evidence(x) + "\n\n" + q + "\nReport:", READ, 64
        )
    if k == "tat":
        mat = ("Table:\n" + x["grid"], "Notes:\n" + x["notes"])[idx]
        return Request(
            name,
            (
                "Extract only the figures needed for the question. For each figure include its label, year, sign and unit. "
                "Use one short line. If no relevant figures are given return NONE. Do not compute the answer.\n\n"
                + mat
                + "\n\nQuestion: "
                + x["q"]
                + "\nReport:"
            ),
            READ,
            64,
        )
    assert k == "bundle"
    return subreport(x, range(3 * idx + 1, 3 * idx + 4), name, 128)


def subreport(x, indices, role, equal):
    qs = "\n".join(f"{i}. " + x["qs"][i - 1] for i in indices)
    return Request(
        role,
        "Use only the supplied evidence. "
        + BUNDLE
        + "\n\n"
        + body(x)
        + "\n\nQuestion:\n"
        + qs
        + "\nAnswer:",
        FINAL,
        equal,
    )


def initial(x):
    k = x["kind"]
    out = [Request("direct", whole(x), ALL), Request("plan", whole(x, True), FINAL)]
    if k in ("wiki", "tat", "bundle"):
        out.extend(part(x, i) for i in range(2))
        return out
    if k == "fin":
        mat = body(x)
        msg = (
            "Find the figures that are needed. Give a short list with labels, years, signs and units. "
            "Do not compute the result. Leave out irrelevant numbers."
        )
    elif k == "mu":
        docs = x["docs"]
        mat = lines([docs[i] for i in sorted(bm25(docs, x["q"], 4))])
        msg = (
            "Find the intermediate people, places, events or other facts needed for the question. "
            "Give only a short factual search note containing their names and relations, no explanation."
        )
    elif x.get("question_only"):
        return out + [
            Request(
                "read",
                "Identify the items requested using your own knowledge. Give only their names, one per line, without values. If no items are found return NONE.\n\nQuestion: "
                + x["q"]
                + "\nReport:",
                READ,
                48,
            )
        ]
    else:
        mat = evidence(x)
        msg = "Identify the items requested using these passages. Give only their names, one per line, without values. If no items are found return NONE."
    out.append(
        Request(
            "read",
            msg + "\n\n" + mat + "\n\nQuestion: " + x["q"] + "\nReport:",
            READ,
            48 if k == "fan" else 96,
        )
    )
    return out


def follow(x, replies):
    k = x["kind"]
    q = x["q"]
    facts = [report(r) for r in replies]
    if k == "bundle":
        return []
    if k == "fan":
        labels = names(replies[0])
        if not labels:
            return []
        out = []
        materials = []
        for i, key in enumerate(labels):
            if x.get("question_only"):
                materials.append(key)
                prompt = (
                    "Use your own knowledge. Give the short value for the requested item, or UNKNOWN. Give only the value."
                    "\n\nQuestion: " + q + "\nRequested item: " + key + "\nValue:"
                )
                out.append(Request(f"item{i}", prompt, HIGH, 208 // len(labels)))
                continue
            context = lines(lookup(q, key, k=2))
            materials.append(key + "\n" + context)
            prompt = (
                "Use the supplied passages. Give the short value for the requested item, or UNKNOWN. Give only the value."
                "\n\n" + context + "\n\nQuestion: " + q + "\nRequested item: " + key + "\nValue:"
            )
            out.append(Request(f"item{i}", prompt, HIGH, 208 // len(labels)))
        lead = (
            "Use your own knowledge to answer for the supplied items. "
            if x.get("question_only")
            else "Use the supplied item reports to answer the question. "
        )
        bulk = lead + MAP + "\n\n" + lines(materials) + "\n\nQuestion: " + q + "\nAnswer:"
        return [Request("bulk", bulk, HIGH, 208), *out]
    if k == "wiki":
        msg = "Answer with the exact film title only."
        material = "\n".join(f"{f}: {r}" for f, r in zip(x["films"], facts))
    elif k == "tat":
        msg = financial(k, True)
        material = "Table report: " + facts[0] + "\nNotes report: " + facts[1]
    elif k == "fin":
        msg = financial(k, True)
        material = facts[0]
    else:
        docs = x["docs"]
        seen = set(bm25(docs, q, 4))
        pool = [d for i, d in enumerate(docs) if i not in seen]
        ids = bm25(pool, q + " " + facts[0], 4)
        material = (
            "Search note: "
            + facts[0]
            + "\nAdditional passages:\n"
            + lines([pool[i] for i in sorted(ids)])
        )
        msg = "Give only the shortest correct answer."
    prompt = CLOSE + " " + msg + "\n\n" + material + "\n\nQuestion: " + q + "\nAnswer:"
    return [Request("solve", prompt, FINAL, 128 if len(facts) == 2 else 160)]
