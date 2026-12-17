"""Small-sample value regressions. Context is visible before the first payment."""

from math import log1p, sqrt
from statistics import mean


def features(task, direct, side):
    return [
        log1p(task["words"]),
        log1p(task["numbers"]),
        task["percentage"],
        log1p(task["grid_rows"]),
        log1p(direct),
        side / max(direct, 1.0),
    ]


def from_card(card):
    f = card["first"]

    def size(k):
        return card["nodes"][f[k]]["inputs"]["q4"]

    return features(
        card["task"], size("direct"), size("left") if "left" in f else size("read") if "read" in f else 0
    )


def from_view(v):
    def size(k):
        return v["options"][k][0]["inputs"]["q4"]

    return features(
        v["task"],
        size("direct"),
        size("pair") if "pair" in v["options"] else size("read") if "read" in v["options"] else 0,
    )


def center(X):
    cols = list(zip(*X))
    mu = list(map(mean, cols))
    sd = [sqrt(mean((v - m) ** 2 for v in c)) for c, m in zip(cols, mu)]
    return (mu, sd)


def scale(x, info):
    mu, sd = info
    return [max(-2.0, min(2.0, (a - b) / s)) if s > 1e-6 else 0.0 for a, b, s in zip(x, mu, sd)]


def ridge(X, y):
    """Solve the centered ridge problem with one unit of penalty per sample."""
    n = len(X)
    cols = list(zip(*X))

    def dot(a, b):
        return sum(x * z for x, z in zip(a, b))

    matrix = [
        [dot(a, b) / n + int(i == j) for j, b in enumerate(cols)] + [dot(a, y) / n]
        for i, a in enumerate(cols)
    ]
    for i, row in enumerate(matrix):
        row[:] = [v / row[i] for v in row]
        for j, other in enumerate(matrix):
            if i != j:
                other[:] = [a - other[i] * b for a, b in zip(other, row)]
    return [row[-1] for row in matrix]


def status(kind, r):
    if kind == "bundle":
        n = len(r["filled"])
        return "complete" if n == 6 else "partial" if n > 0 else "empty"
    if r["missing"] or r.get("option") is False or r.get("pairs") == 0:
        return "empty"
    if r.get("valid") is False:
        return "malformed"
    if r.get("quoted") is False:
        return "unquoted"
    return "complete"


def retry_values(cards, mixed):
    """Expected quality of the purchased answer and a fresh alternative given the same observed status."""
    from collections import defaultdict

    groups = defaultdict(list)
    for card in cards:
        kind = card["task"]["kind"]
        if card.get("panel"):
            continue
        for name, alternate in (("direct", "plan"), ("plan", "direct")):
            root = card["nodes"][card["first"][name]]
            second = card["nodes"][card["first"][alternate]]
            for m in root["shown"]:
                if not mixed and not m.startswith("q"):
                    continue
                rec = root["records"][m]["256"]
                extra = {
                    b: second["records"][b]["256"]["score"]["points"]
                    for b in second["shown"]
                    if mixed or b.startswith("q")
                }
                groups[kind, name, m].append(
                    (status(kind, rec["signal"]), dict(retain=rec["score"]["points"], **extra))
                )
    out = {}
    for key, items in groups.items():
        estimates = {}
        for state in sorted({s for s, _ in items} | {"default"}):
            matches = [r for s, r in items if s == state]
            levels = {}
            for tag in items[0][1]:
                prior = mean(r[tag] for s, r in items)
                levels[tag] = (sum(r[tag] for r in matches) + 4 * prior) / (len(matches) + 4)
            estimates[state] = levels
        out["/".join(key)] = estimates
    return out
