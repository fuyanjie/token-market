"""Recompute the held-out contrasts from paired cell totals, without model calls."""
import argparse
import csv
from functools import lru_cache
from pathlib import Path
from statistics import mean

DATA = Path(__file__).parent / "data"
BLOCKS, LAYOUTS, WALLETS = 9, 30, 18


def cells(name):
    with (DATA / f"{name}.csv").open(newline="", encoding="utf-8") as stream:
        rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    keys = [(r["block"], r["supply"]) for r in rows]
    layouts = sorted({s for _, s in keys})
    if len(layouts) != LAYOUTS or keys != [(b, s) for b in range(BLOCKS) for s in layouts]:
        raise ValueError(f"{name}: expected a complete, ordered block × supply grid")
    return rows


@lru_cache
def weights():
    """Resample blocks and layouts independently, pairing every arm within a cell."""
    import numpy as np

    rng = np.random.default_rng(82012)
    counts = []
    for n in (BLOCKS, LAYOUTS):
        indices = rng.integers(n, size=(5000, n))
        counts.append((indices[:, :, None] == np.arange(n)).sum(axis=1) / n)
    return (counts[0][:, :, None] * counts[1][:, None, :]).reshape(5000, -1)


def report(values, intervals, joint=False, show=None):
    names = list(values)
    points = [mean(values[k]) / WALLETS for k in names]
    if intervals:
        import numpy as np

        draws = weights() @ (np.array(list(values.values())).T / WALLETS)
        if joint:
            sd = draws.std(axis=0, ddof=1)
            critical = np.quantile(np.max(np.abs((draws - points) / sd), axis=1), 0.95)
            lo, hi = points - critical * sd, points + critical * sd
        else:
            lo, hi = np.quantile(draws, [0.025, 0.975], axis=0)
    for i, name in enumerate(names):
        if show is None or name in show:
            band = f"  [{lo[i]:+.6f}, {hi[i]:+.6f}]" if intervals else ""
            print(f"{name:28s} {points[i]:+.6f}{band}")


def primary(intervals):
    rows = cells("primary")
    print("U: average counts per 24 tasks")
    for w in ("H", "A"):
        for route in ("single4", "pair49"):
            key = w + "_" + route
            g, y = [mean(r[key + "_" + score] for r in rows) / WALLETS for score in ("G", "Y")]
            print(f"{key:16s} G={g:.6f}  Y={y:.6f}")
    print("\n(pair49 - single4) in A minus H | marginal intervals")
    panel = {}
    for score in ("G", "Y"):
        def gap(row, world):
            return row[f"{world}_pair49_{score}"] - row[f"{world}_single4_{score}"]
        panel["I_" + score] = [gap(r, "A") - gap(r, "H") for r in rows]
    report(panel, intervals)


def replication(intervals):
    rows = cells("replication")
    print("\nFresh layouts: avoid - fixed, Y | simultaneous bands over 2 estimates")
    panel = {k: [r[k + "_avoid_Y"] - r[k + "_fixed_Y"] for r in rows]
             for k in ("linked", "unlinked")}
    report(panel, intervals, joint=True)


def placement(intervals):
    rows = cells("placement")
    panel = {}
    focus = []
    for k in ("raw_linked", "raw_partial", "raw_unlinked", "given_linked"):
        for j in (1, 2, 3):
            key = f"{k}_{j}"
            panel[key] = [r[key + "_avoid_Y"] - r[key + "_fixed_Y"] for r in rows]
        other = [(b + c) / 2 for b, c in zip(panel[k + "_2"], panel[k + "_3"])]
        panel[k + "_other"] = other
        panel[k + "_gamma"] = [a - d for a, d in zip(panel[k + "_1"], other)]
        focus.append(k + "_1")
    print("\nControlled placement: D1, Y | simultaneous bands over 20 estimates")
    report(panel, intervals, joint=True, show=focus)
    print("\nGamma = D1 - (D2 + D3)/2 | marginal intervals")
    report({k: col for k, col in panel.items() if k.endswith("_gamma")}, intervals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intervals", action="store_true", help="add 95%% intervals using NumPy")
    options = parser.parse_args()
    primary(options.intervals)
    replication(options.intervals)
    placement(options.intervals)
