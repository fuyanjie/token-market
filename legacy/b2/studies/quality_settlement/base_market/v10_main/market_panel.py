"""Paired main-roster and optional-proof tariff comparisons on the public receipt panel."""
import argparse
import csv
import gzip
import importlib.util
import math
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "four_models"))
import replay as four

spec = importlib.util.spec_from_file_location("proof_contract", HERE.parent / "proof_contract/study.py")
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)
base = four.base


def write(folder, name, rows):
    with (folder / name).open("w") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)


def summary(label, rows, area):
    selected = [r for r in rows if area == "all" or r["filled"] and r["cross"] == (area == "cross")]
    sums = {k: sum(r[k] for r in selected) for k in
            ("filled", "correct", "clean", "proof", "available", "protected", "selected", "paid", "retained", "refund")}
    certified = sum(r["proof"] and r["clean"] for r in selected)
    return dict(panel=label, area=area, requests_all=len(rows), **sums, certified_clean=certified,
                certified_per100_all=100*certified/len(rows), cost_per_clean=sums["paid"]/sums["clean"],
                three=sum(r["model"] == four.THREE for r in selected), seven=sum(r["model"] == four.SEVEN for r in selected))


def public_orders(folder, policy_key):
    return {(int(r["seed"]), int(r["step"])): r for r in four.read_csv(HERE.parent / folder / "orders.csv.gz")
            if r[policy_key] == "public"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixed-size", action="store_true", help="reproduce the historical 40-store service replacement")
    args = parser.parse_args()
    folder_out = HERE if args.fixed_size else HERE / "expanded"
    folder_out.mkdir(exist_ok=True)
    main_arm = "four" if args.fixed_size else "expanded"
    controls = ["original"] if args.fixed_size else ["original", "capacity_control"]
    config = base.load_config("configs/v10/scale.yaml")
    config["market"].update(config["procurement_panel"])
    reference = {False: public_orders("receipt_access", "policy"), True: public_orders("four_models", "arm")}
    with tempfile.TemporaryDirectory() as folder:
        cache = four.output_cache(folder)
        shutil.copyfile(cache.path, config["run"]["cache_file"])
    backends = base.build_backends(config, {"mock", "local_hf"}, cache)
    totals, roster, by_seed = [], [], []
    paired = {}
    with gzip.open(folder_out / "orders.csv.gz", "wt") as f:
        writer = None
        for label, multiplier in [(k, None) for k in [*controls, main_arm]] + [
                (f"{main_arm}_{k}fee", k) for k in (0, 1, 2, 4, 8)]:
            rows = []
            for seed in base.TEST:
                old_roster = base.cfg_for(seed)
                if label == "original":
                    cfg = old_roster
                elif args.fixed_size:
                    cfg = four.services(seed)
                    for model in (four.THREE, four.SEVEN):
                        cfg["models"][model] = dict(cfg["models"][model], listing_reference=four.MID)
                else:
                    cfg = base.materialize(config, seed)
                    assert cfg["sellers"][:40] == old_roster["sellers"] and len(cfg["sellers"]) == 46
                    if label == "capacity_control":
                        for seller in cfg["sellers"][40:]:
                            seller.update(actual_model=four.MID, claimed_model=four.MID)
                rep = base.Reputation(cfg["models"], base.stats)
                if label == main_arm:
                    for s in cfg["sellers"]:
                        roster.append(dict(seed=seed, seller=s["id"], listed=s["claimed_model"], strategy=
                                           "+".join(s.get("strategy", {}).get("attack_modes", [])) or "honest",
                                           unit_quote=s["price_per_1k"], region=s["jurisdiction"]))
                orders = contract.run(seed, multiplier is not None, premium=(multiplier or 0)*contract.FEE,
                                      cfg=cfg, backends=backends, rep=rep)
                for r in orders:
                    old = reference[args.fixed_size and label != "original"][seed, r["step"]]
                    assert (r["task"], r["buyer"]) == (old["task"], old["buyer"])
                    if label == "original" or args.fixed_size and multiplier is None:
                        for k in ("seller", "filled", "correct", "clean", "selected", "proof"):
                            assert ("" if r[k] is None else str(r[k])) == old[k], (seed, r["step"], k, r[k], old[k])
                        archived_paid = float(old["paid"]) if args.fixed_size and label != "original" else sum(float(old[k]) for k in ("purchase","audit","verify"))
                        assert math.isclose(r["paid"], archived_paid, abs_tol=1e-9)
                    if label == main_arm:
                        prev = reference[False][seed, r["step"]]
                        was_filled = int(prev["filled"])
                        if was_filled and r["filled"]:
                            change = "same_store" if prev["seller"] == r["seller"] else "switched_store"
                        elif was_filled or r["filled"]:
                            change = f"{main_arm}_only" if r["filled"] else "old_only"
                        else:
                            change = "neither"
                        paired.setdefault(change, Counter()).update(requests=1, old_clean=int(prev["clean"]),
                                                                    **{f"{main_arm}_clean":r["clean"]})
                    if writer is None:
                        writer = csv.DictWriter(f, ["panel", *r])
                        writer.writeheader()
                    writer.writerow(dict(panel=label, **r))
                rows.extend(orders)
                by_seed.append(dict(seed=seed, **summary(label, orders, "all")))
            totals.extend(summary(label, rows, area) for area in ("all", "home", "cross"))
            print(label, totals[-3]["clean"], flush=True)
    write(folder_out, "markets.csv", by_seed)
    write(folder_out, "summary.csv", totals)
    write(folder_out, "roster.csv", roster)
    write(folder_out, "paired_roster.csv", [dict(category=k, **v, delta=v[f"{main_arm}_clean"]-v["old_clean"])
                                for k,v in paired.items()])


if __name__ == "__main__":
    main()
