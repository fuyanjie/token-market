"""Evaluator-only references and intermediate diagnostics."""

import re


import math

from market82.parsing import (
    norm,
    plain,
    amount,
    parse_scaled,
    packet,
    mapping,
    answer,
    date,
    number_string,
)


def match_fin(x, y):
    if x is None or y is None:
        return False
    if isinstance(x, str) or isinstance(y, str):
        return x == y
    return math.isclose(x, y, rel_tol=1e-3, abs_tol=1e-5)


def fin_value(s, formula=False):
    s = plain(s)
    if s in ("yes", "no"):
        return s
    return amount(s, formula)


def fin_pair(ref):
    return fin_value(ref["answer"]), fin_value(ref["exe_ans"])


def agreement(ref):
    a, b = fin_pair(ref)
    if a is None or b is None:
        return "parse"
    if match_fin(a, b):
        return "agree"
    if isinstance(a, str) or isinstance(b, str):
        return "other"
    t = number_string(ref["answer"])
    digits = len(t.rstrip("% ").split(".")[1].strip(" )")) if "." in t else 0
    eps = 0.5 * 10 ** (-digits) / (100 if "%" in t else 1)
    if abs(a - b) <= eps + 5e-6:
        return "rounding"
    if abs(a + b) <= eps + 5e-6:
        return "sign"
    if min(abs(a - 100 * b), abs(a - b / 100)) <= eps + 5e-6:
        return "scale"
    return "other"


def grade_tat(pair, ref):
    if pair is None:
        return False
    value, scale = pair
    if scale != (ref["scale"] or "none").lower():
        return False
    gold = ref["answer"]
    if ref["answer_type"] in ("count", "arithmetic"):
        if isinstance(value, str):
            value = amount(value.rstrip("%") if scale == "percent" else value, False)
        return value is not None and abs(value - float(gold)) <= 0.00500001
    pred = [plain(t) for t in str(value).split("~")]
    target = [plain(t) for t in (gold if isinstance(gold, list) else [gold])]
    return sorted(pred) == sorted(target)


def mapping_score(text, ref):
    true = {plain(k): plain(v) for k, v in ref.items()}
    got, lines = mapping(text)
    hits = sum(got.get(k) == [v] for k, v in true.items())
    return dict(
        hits=hits,
        offered=lines,
        expected=len(true),
        y=int(hits == lines == len(true)),
        points=2 * hits / (len(true) + lines),
    )


def score(x, ref, role, text, *, key=None):
    kind = x["kind"]
    if kind == "bundle":
        allowed = list(range(1, 7))
        if role == "left":
            allowed = allowed[:3]
        if role == "right":
            allowed = allowed[3:]
        if role.startswith("fix"):
            allowed = [int(role[3:])]
        got, extra = packet(text, allowed)
        correct = [n for n, record in got.items() if grade_tat(record, ref[n - 1])]
        return dict(
            ids=correct,
            filled=sorted(got),
            extra=extra,
            y=int(len(correct) == 6 and extra == 0),
            points=len(correct) / 6,
        )
    if role in ("left", "right", "read"):
        return {}
    if kind == "fan":
        if role.startswith("item"):
            true = {plain(k): plain(v) for k, v in ref.items()}
            hit = int(plain(key) in true and plain(text) == true[plain(key)])
            return dict(
                hits=hit,
                offered=1,
                expected=len(true),
                y=int(hit == len(true)),
                points=2 * hit / (len(true) + 1),
            )
        return mapping_score(text, ref)
    s = answer(text)
    if kind == "wiki":
        hit = norm(s) == norm(ref["answer"])
    elif kind == "mu":
        hit = any(norm(s) == norm(r) for r in ref["answers"] if norm(r))
    elif kind == "tat":
        hit = grade_tat(parse_scaled(s, role != "direct"), ref)
    elif kind == "fin":
        a, b = fin_pair(ref)
        pred = fin_value(s, role != "direct")
        hit = any((pred == t if ref.get("exact_integer") else match_fin(pred, t)) for t in ref["checked"])
        return dict(
            y=int(hit), points=int(hit), exe=int(match_fin(pred, b)), human=int(match_fin(pred, a))
        )
    else:
        raise ValueError(kind)
    return dict(y=int(hit), points=int(hit))


def operands(s):
    s = re.sub(r"(?:#|const_)\d+(?:\.\d+)?", "", s)
    return set(float(v) for v in re.findall(r"\d+(?:\.\d+)?", number_string(s)))


ALIASES = {
    "Ewald André Dupont": ("E. A. Dupont",),
    "Siddalingaiah": ("S. Siddalingaiah",),
    "Joe De Grasse": ("Joseph De Grasse",),
    "André de Toth": ("Andre DeToth",),
}


def person(s):
    s = re.sub(r" \(.*\)$", "", s)
    for principal, aliases in ALIASES.items():
        if s in aliases:
            return principal
    return s


def film_facts(x, ref):
    triples = ref["evidence"]
    directors = {norm(a): person(b) for a, r, b in triples if r == "director"}
    dates = {person(a).casefold(): b for a, r, b in triples if r == "date of " + x["date"]}
    return [(d, dates.get(d.casefold(), "")) for d in (directors.get(norm(f), "") for f in x["films"])]


def factual(x, ref, reports):
    """The annotated steps are read only when measuring the completed path."""
    k = x["kind"]
    if k == "wiki":
        checks = []
        for (d, target), t in zip(film_facts(x, ref), reports):
            y = date(target) if target else None
            if not (d and y):
                return None
            named = any(
                " " + norm(name) + " " in " " + norm(t) + " " for name in (d, *ALIASES.get(d, ()))
            )
            checks.append(named and date(t)[:1] == y[:1])
        return sum(checks) / 2
    if k in ("fin", "tat"):
        labels = operands(ref.get("step_expression", ref["program" if k == "fin" else "derivation"]))
        hits = operands(" ".join(reports))
        return len(labels & hits) / len(labels) if labels else None
    if k == "mu":
        facts = [norm(r["answer"]) for r in ref["steps"][:-1]]
        facts = [v for v in facts if v]
        return (
            sum(" " + a + " " in " " + norm(reports[0]) + " " for a in facts) / len(facts)
            if facts
            else None
        )
    if k == "fan":
        from trials.orders import names

        gold = {plain(t) for t in ref}
        return len(gold & set(map(plain, names(reports[0])))) / len(gold)
    return None
