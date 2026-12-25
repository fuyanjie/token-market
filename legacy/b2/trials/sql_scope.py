"""Source-only survey of unaggregated WikiSQL lookups with multiple distinct answers."""


def clean(v):
    return " ".join(str(v).lower().split())


def resolve(tbl, sql):
    if sql["agg"] or not sql["conds"]:
        return None
    if any(op != 0 or tbl["types"][col] != "text" for col, op, _ in sql["conds"]):
        return None
    rows = tbl["rows"]
    return [
        (i, clean(row[sql["sel"]]))
        for i, row in enumerate(rows)
        if all(clean(row[col]) == clean(value) for col, op, value in sql["conds"])
    ]


def multiple(tbl, sql):
    hits = resolve(tbl, sql)
    if not hits or not 3 <= len(hits) <= 15 or len(hits) != len(set(z for _, z in hits)):
        return
    if not (10 <= len(tbl["rows"]) <= 72 and 2 <= len(tbl["header"]) <= 9):
        return
    if any(v in ("", "—", "-", "none", "n/a") or "|" in v or "\n" in v for _, v in hits):
        return
    if len(str(tbl["rows"])) > 7000:
        return
    return hits
