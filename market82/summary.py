"""Scores count parent tasks, never individual service calls."""


def summarize(parents, ledger, seat):
    p = [x for x in parents if x["seat"] == seat]
    l = [x for x in ledger if x["seat"] == seat]

    def total(k):
        return sum(x[k] for x in p)

    paid = total("paid")
    return dict(
        n=len(p),
        answered=total("done"),
        orders=len(l),
        multi=total("split"),
        decomposed=total("started"),
        Y=total("y"),
        D=total("d"),
        G=total("g"),
        U=round(total("points"), 6),
        UG=round(total("clean_points"), 6),
        paid=round(paid, 6),
        left=round(p[-1]["left"], 6),
        local=total("local"),
        local_G=sum(r["g"] * r["local"] for r in p),
        local_U=round(sum(r["points"] * r["local"] for r in p), 6),
        retry=total("retry"),
        repair=total("repair"),
        closed_split=total("finalized"),
        UA=round(total("adopted_points"), 6),
        UP=round(total("partial_points"), 6),
        UD=round(total("delivered_points"), 6),
        input=total("input"),
        output=total("output"),
        billed=total("billed"),
        extra=round(total("extra"), 6),
        realized=total("realized"),
        per_G=round(paid / total("g"), 6) if total("g") else None,
        breaches=total("breach"),
        swapped=total("swaps"),
        shortened=total("short"),
        cut=total("cuts"),
        overcharged=total("billed_more"),
        cross_family=total("mixed"),
        cross_store=total("cross"),
    )
