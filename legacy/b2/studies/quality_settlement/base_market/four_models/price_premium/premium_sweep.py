"""Paired public-receipt procurement with a common markup on 3B and 7B quotes."""
import csv
import gzip
import multiprocessing
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import replay as four

GRID = (0, 1, 2, 5, 10, 20, 50, 100, 200)


def run_price(pct):
    markets = []
    with gzip.open(HERE / f"orders_{pct}.csv.gz", "wt", compresslevel=3) as f:
        writer = None
        for seed in four.base.TEST:
            cfg = four.services(seed)
            for seller in cfg["sellers"]:
                if seller["actual_model"] in (four.THREE, four.SEVEN):
                    seller["price_per_1k"] = round(seller["price_per_1k"] * (100 + pct) / 100, 8)
            rep = four.base.Reputation(cfg["models"], listings)
            rows, counts = four.replay(seed, "public", cfg, backends, rep)
            for r in rows:
                old = reference[seed, r["step"]]
                assert all(r[k] == old[k] for k in ("buyer", "kind", "task"))
                if pct == 0:
                    assert all(("" if v is None else str(v)) == old[k] for k, v in r.items())
                if writer is None:
                    writer = csv.DictWriter(f, rows[0])
                    writer.writeheader()
                writer.writerow(r)
            markets.append(dict(premium_pct=pct, seed=seed, requests=len(rows),
                                original_clean=original[seed], **counts))
    print(f"+{pct}%: {sum(r['clean'] for r in markets)} qualified", flush=True)
    return markets


def main():
    global reference, original, backends, listings
    reference = {(int(r["seed"]), int(r["step"])): r for r in four.read_csv(four.HERE/"orders.csv.gz")
                 if r["arm"] == "public"}
    original = {}
    for r in four.read_csv(four.HERE.parent/"receipt_access/orders.csv.gz"):
        if r["policy"] == "public":
            seed = int(r["seed"])
            assert r["task"] == reference[seed, int(r["step"])]["task"]
            original[seed] = original.get(seed, 0) + int(r["clean"])
    assert len(reference) == 9600 and sum(original.values()) == 5611
    listings = dict(four.base.stats)
    listings.update({m: listings[four.MID] for m in (four.THREE, four.SEVEN)})
    with tempfile.TemporaryDirectory() as folder:
        cache = four.output_cache(folder)
        backends = four.base.build_backends(four.base.BASE, {"local_hf", "mock"}, cache)
        with multiprocessing.get_context("fork").Pool(9) as pool:
            by_price = dict(zip(GRID, pool.map(run_price, GRID)))
            totals = {p:sum(r["clean"] for r in group) for p, group in by_price.items()}
            assert totals[0] == 5761
            fine = set()
            for threshold in (5761, 5612):
                for lo, hi in zip(GRID, GRID[1:]):
                    if totals[lo] >= threshold > totals[hi]:
                        fine.update(range(1, hi))
                        break
            extra = sorted(fine.difference(GRID))
            by_price.update(zip(extra, pool.map(run_price, extra)))
    markets = [r for p in sorted(by_price) for r in by_price[p]]
    four.market.write_csv("markets.csv", markets, HERE)
    boot = np.random.default_rng(3001).integers(0, len(original), size=(10000, len(original)))
    summary = []
    for p in sorted(by_price):
        group = by_price[p]
        d = np.array([r["clean"]-r["original_clean"] for r in group])
        lo, hi = np.percentile(d[boot].mean(axis=1)/4.8, [2.5,97.5])
        totals = {k:sum(r[k] for r in group) for k in ("requests", *four.METRICS)}
        summary.append(dict(premium_pct=p, **totals, vs_original=int(d.sum()),
                            vs_zero=totals["clean"]-5761, positive_markets=int(sum(d>0)),
                            ci_low_per100=lo, ci_high_per100=hi))
    four.market.write_csv("summary.csv", summary, HERE)


if __name__ == "__main__":
    main()
