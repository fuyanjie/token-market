"""Matched deployments. Each policy replaces exactly one of six buyers in a fresh market."""

from dataclasses import replace
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
from statistics import mean, fmean, pstdev
import csv
import random
from .buyers import buyer, PEERS
from .client import External
from .episode import Episode


def deployment(
    cards,
    config,
    seat,
    method,
    *,
    text=False,
    peers=PEERS,
    weights=None,
    shock=None,
    waive=False,
    response=None,
):
    if isinstance(method, Path):
        focal = External(method)
    else:
        focal = nullcontext(
            buyer(method, **({"weights": weights} if weights else {}))
            if isinstance(method, str)
            else method
        )
    with focal as bot:
        session = Episode(
            cards, config, seat, peers=peers, text=text, shock=shock, waive=waive, response=response
        )
        v = session.reset()
        while v is not None:
            v = session.step(bot.select(v))
        return session.score, session._market


def layouts(base, seed, count):
    rng = random.Random(seed)
    return [
        replace(base, layout=rng.randrange(10000, 1000000000), order=rng.randrange(10000, 1000000000))
        for _ in range(count)
    ]


@lru_cache(maxsize=4)
def resamples(n):
    rng = random.Random(927526 + n)
    return [rng.choices(range(n), k=n) for _ in range(5000)]


def quantile(values, p):
    pos = p * (len(values) - 1)
    i = int(pos)
    return values[i] + (pos - i) * (values[i + 1] - values[i])


def endpoint(values, p):
    return round(quantile(values, p), 6)


def matched_intervals(effects):
    """Use the same resampled markets for every buyer and endpoint."""
    n = len(next(iter(effects.values()))["UG"])
    indices = resamples(n)
    largest = [0.0] * len(indices)
    lo = [0.0] * len(indices)
    hi = [0.0] * len(indices)
    widths = {}
    out = {}
    for name, series in effects.items():
        row = out[name] = {}
        for k, vector in series.items():
            center = fmean(vector)
            values = [fmean(vector[i] for i in ix) for ix in indices]
            if k in ("UG", "G", "paid"):
                ordered = sorted(values)
                row[f"paired_{k}_lo"] = endpoint(ordered, 0.025)
                row[f"paired_{k}_hi"] = endpoint(ordered, 0.975)
            if k == "G":
                continue
            sd = pstdev(values)
            widths[name, k] = center, sd
            for i, value in enumerate(values):
                dev = value - center
                if sd > 1e-9:
                    largest[i] = max(largest[i], abs(dev) / sd)
                if k == "UG":
                    lo[i] = min(lo[i], dev)
                    hi[i] = max(hi[i], dev)
    radius = quantile(sorted(largest), 0.95)
    span = quantile(sorted(y - x for x, y in zip(lo, hi)), 0.95)
    top = max(widths[name, "UG"][0] for name in effects)
    for name, row in out.items():
        for k in ("U", "UD", "UG", "paid"):
            center, scale = widths[name, k]
            row[f"simultaneous_{k}_lo"] = round(center - radius * scale, 6)
            row[f"simultaneous_{k}_hi"] = round(center + radius * scale, 6)
        gap = top - widths[name, "UG"][0]
        row["leader_gap_UG"] = round(gap, 6)
        row["all_pairs_UG_radius"] = round(span, 6)
        row["within_UG_band"] = int(gap <= span + 1e-10)
    return out


def results(rows):
    measures = (
        "G",
        "Y",
        "D",
        "UG",
        "U",
        "UD",
        "UA",
        "UP",
        "paid",
        "local_U",
        "retry",
        "repair",
        "decomposed",
        "orders",
        "multi",
        "answered",
        "peer_G",
        "peer_UG",
        "profit",
    )
    groups = {}
    for row in rows:
        k = (row["block"], row["seat"], (row.get("supply"), row.get("cycle", 0)))
        bucket = groups.setdefault(row["policy"], {})
        if k in bucket:
            raise ValueError("Repeated focal wallet")
        bucket[k] = row
    reference = next(iter(groups.values()))
    effects = {}
    output = []
    for name, group in groups.items():
        if group.keys() != reference.keys():
            raise ValueError("Incomplete matched wallets")
        summary = dict(
            policy=name,
            blocks=len({b for b, s, t in group}),
            wallets=len(group),
            tasks=sum(x["n"] for x in group.values()),
        )
        for key in measures:
            summary[key] = round(mean(r[key] for r in group.values()), 6)
            summary["delta_" + key] = round(mean(group[k][key] - reference[k][key] for k in reference), 6)
        blocks = sorted({k[0] for k in group})
        if len(blocks) > 1:
            effects[name] = {
                metric: [
                    fmean(group[k][metric] - reference[k][metric] for k in group if k[0] == b)
                    for b in blocks
                ]
                for metric in ("UG", "G", "paid", "U", "UD")
            }
        output.append(summary)
    if effects:
        intervals = matched_intervals(effects)
        for row in output:
            row.update(intervals[row["policy"]])
    return output


def write(path, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        csvfile = csv.DictWriter(stream, fieldnames=list(rows[0]))
        csvfile.writeheader()
        csvfile.writerows(rows)


def main():
    from .arena import comparative

    comparative()


if __name__ == "__main__":
    main()
