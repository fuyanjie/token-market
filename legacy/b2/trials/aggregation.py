"""Matched models, equal total token allowances, source-defined strata and simple local controls."""

import re


from trials.sql_scope import clean


def terms(s):
    return [w[:-1] if w.endswith("s") and len(w) > 3 else w for w in re.findall(r"[a-z0-9]+", clean(s))]


def lexical(x):
    """Literal match for WHERE clauses, lexical overlap for the requested column."""
    q = terms(x["q"])
    hot = set(q) - set(
        "the a an and or on what for is of are in which at to as that where how do from".split()
    )
    cols = x["cols"]
    rows = x["rows"]
    options = []
    for j, name in enumerate(cols):
        group = {}
        for i, row in enumerate(rows):
            group.setdefault(clean(row[j]), set()).add(i)
        for v, ids in group.items():
            phrase = terms(v)
            if not phrase or not hot.intersection(phrase):
                continue
            if len(ids) < 3:
                continue
            if (" " + " ".join(phrase) + " ") in (" " + " ".join(q) + " "):
                options.append((len(phrase), len(v), j, v, ids))
    choices = set(range(len(rows)))
    filters = {}
    for size, length, j, v, ids in sorted(options, reverse=True):
        shared = choices & ids
        if j not in filters and len(shared) >= 3:
            choices = shared
            filters[j] = v
    if not filters:
        return "NONE"
    other = hot - set(w for v in filters.values() for w in terms(v))

    def rank(j):
        head = set(terms(cols[j]))
        return (
            len(head & other),
            len(head & hot),
            len({clean(rows[i][j]) for i in choices}) == len(choices),
            -j,
        )

    select = max((j for j in range(len(cols)) if j not in filters), key=rank, default=None)
    if select is None:
        return "NONE"
    return "\n".join(str(i + 1) + " | " + str(rows[i][select]) for i in sorted(choices))
