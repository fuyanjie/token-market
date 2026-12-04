"""Independent posted-price contrasts in the cached 40-seller public-receipt market."""
import csv
import gzip
import multiprocessing
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
import replay as four

def run_pair(pair):
    p3, p7 = pair
    markets = []
    with gzip.open(HERE / f"orders_{p3}_{p7}.csv.gz", "wt", compresslevel=3) as f:
        writer = None
        for seed in four.base.TEST:
            cfg = four.services(seed)
            changes = {four.THREE:p3, four.SEVEN:p7}
            for seller in cfg["sellers"]:
                premium = changes.get(seller["actual_model"], 0)
                if premium:
                    seller["price_per_1k"] = round(seller["price_per_1k"] * (100+premium)/100, 8)
            reputation = four.base.Reputation(cfg["models"], listings)
            rows, counts = four.replay(seed, "public", cfg, backends, reputation)
            for r in rows:
                old = reference[seed, r["step"]]
                assert all(r[k] == old[k] for k in ("buyer", "task", "kind"))
                if p3 == p7:
                    compare = anchors[p3][seed, r["step"]]
                    assert all(("" if v is None else str(v)) == compare[k] for k,v in r.items())
                if writer is None:
                    writer = csv.DictWriter(f, rows[0])
                    writer.writeheader()
                writer.writerow(r)
            markets.append(dict(p3=p3, p7=p7, seed=seed, requests=len(rows), **counts))
    return markets


def main():
    global backends, listings, reference, anchors
    anchors = {p:{(int(r["seed"]), int(r["step"])):r for r in four.read_csv(HERE.parent/f"orders_{p}.csv.gz")}
               for p in (0,6,7)}
    reference = anchors[0]
    listings = dict(four.base.stats)
    listings.update({model:listings[four.MID] for model in (four.THREE, four.SEVEN)})
    prices = [int(r["premium_pct"]) for r in four.read_csv(HERE.parent/"summary.csv")]
    pairs = [(0,0)] + [(p,0) for p in prices if p] + [(0,p) for p in prices if p]
    pairs += [(6,6),(6,7),(7,6),(7,7)]
    with tempfile.TemporaryDirectory() as scratch:
        cache = four.output_cache(scratch)
        backends = four.base.build_backends(four.base.BASE, {"local_hf","mock"}, cache)
        with multiprocessing.get_context("fork").Pool(10) as pool:
            groups = pool.map(run_pair, pairs)
    markets = [r for group in groups for r in group]
    summary = []
    for pair, group in zip(pairs, groups):
        sums = {k:sum(r[k] for r in group) for k in ("requests", *four.METRICS)}
        assert sums["requests"] == len(reference) == 9600
        summary.append(dict(p3=pair[0],p7=pair[1],**sums))
    four.market.write_csv("markets.csv", markets, HERE)
    four.market.write_csv("summary.csv", summary, HERE)

if __name__ == "__main__":
    main()
