"""Compare uniform and directional receipt delivery on the fixed 46-store procurement panel."""
import argparse
import csv
import gzip
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

CALLER = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import market_panel as panel
from tokenmarket.cache import OutputCache

base = panel.base


def read_reference():
    with gzip.open(HERE.parent / "expanded/orders.csv.gz", "rt") as f:
        return {(int(r["seed"]), int(r["step"])): r for r in csv.DictReader(f) if r["panel"] == "expanded"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=base.SOURCE/"configs/v10/receipt_corridors.yaml")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    args.config = CALLER / args.config
    args.out = CALLER / args.out
    args.out.mkdir(exist_ok=True, parents=True)
    config = base.load_config(args.config)
    config["market"].update({k:v for k,v in config["procurement_panel"].items() if k != "receipt_corridors"})
    routes = config["procurement_panel"]["receipt_corridors"]
    cache = OutputCache(config["run"]["cache_file"])
    backends = base.build_backends(config, {"mock", "local_hf"}, cache)
    archive = read_reference()
    assert len(archive) == 9600
    markets = []
    totals = defaultdict(Counter)
    with gzip.open(args.out/"orders.csv.gz", "wt") as output:
        writer = None
        for seed in base.TEST:
            cfg = base.materialize(config, seed)
            sellers = {s["id"]:s["jurisdiction"] for s in cfg["sellers"]}
            buyers = {b["id"]:b["jurisdiction"] for b in cfg["buyers"]}
            assert len(sellers) == 46 and len(buyers) == 6
            rep = base.Reputation(cfg["models"], base.stats)
            for arm in ("uniform", "directional"):
                procurement = dict(cfg["procurement_panel"])
                if arm == "uniform":
                    del procurement["receipt_corridors"]
                active = dict(cfg, procurement_panel=procurement)
                records = panel.contract.run(seed, False, cfg=active, backends=backends, rep=rep)
                market = Counter()
                for r in records:
                    old = archive[seed,r["step"]]
                    assert (r["buyer"], r["task"]) == (old["buyer"], old["task"])
                    if arm == "uniform":
                        for k in ("seller","filled","model","cross","selected","receipt","correct","clean","proof"):
                            assert ("" if r[k] is None else str(r[k])) == old[k], (seed,r["step"],k)
                        assert math.isclose(r["paid"],float(old["paid"]),abs_tol=1e-12)
                    origin = buyers[r["buyer"]]
                    dest = sellers[r["seller"]] if r["filled"] else ""
                    route = f"{origin}->{dest}" if dest else ""
                    delay = 0
                    if dest and dest != origin:
                        delay = routes[route]["delay"] if arm == "directional" else 4
                    returned = r["receipt"] is not None
                    ontime = int(returned and r["receipt"] <= r["expiry"])
                    if returned:
                        assert r["selected"] and r["receipt"] == r["close"] + delay
                    assert r["proof"] == ontime*r["correct"]
                    group = dict(requests=1, filled=r["filled"], selected=r["selected"], returned=int(returned),
                                 ontime=ontime, proof=r["proof"], clean=r["clean"], certified=r["clean"]*ontime)
                    market.update(group)
                    totals[arm,"buyer",origin].update(group)
                    if dest:
                        totals[arm,"route",route].update(group)
                    out = dict(scenario=arm, origin=origin,destination=dest,**r)
                    if writer is None:
                        writer = csv.DictWriter(output,out)
                        writer.writeheader()
                    writer.writerow(out)
                assert market["requests"] == 480 and market["selected"] == 2*(market["filled"]//10)
                markets.append(dict(seed=seed,scenario=arm,**market))
    summary = []
    for level, key in sorted({(level,key) for _,level,key in totals}):
        a,b = (totals[arm,level,key] for arm in ("uniform","directional"))
        row = dict(level=level,group=key)
        for k in a:
            row.update({f"uniform_{k}":a[k],f"directional_{k}":b[k],f"delta_{k}":b[k]-a[k]})
        summary.append(row)
    panel.write(args.out, "summary.csv", summary)
    panel.write(args.out, "markets.csv", markets)


if __name__ == "__main__":
    main()
