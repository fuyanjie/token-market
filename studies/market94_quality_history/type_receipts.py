"""Paired shop-wide vs task-type receipts with itemized prices and risk-first verification."""
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from math import isclose

from fee_quote import OUT as ARCHIVE, panel, prepare_panel, write_csv
from fee_quote_results import read

OUT = ARCHIVE.parent / "type_receipts"


def run(seed):
    cfg, pool, backends, settings = prepare_panel()
    cfg["seller_contracts"]["quote_input_fee"] = True
    archive = {(r["scope"], r["mode"], int(r["step"])): r for r in read(ARCHIVE / f"{seed}.csv.gz")}
    reference = {r["scope"]: r for r in read(ARCHIVE / "markets.csv")
                 if int(r["seed"]) == seed and r["mode"] == "itemized"}
    summaries, pairs = [], []
    for scope in ("all", "qwen"):
        sellers = [s for s in cfg["sellers"] if scope == "all" or s["backend"] == "local_hf"]
        for mode in ("shop", "type"):
            setting = dict(cfg, sellers=sellers, market=dict(cfg["market"], risk_receipts_by_type=mode == "type"))

            def save(step, row, qualified):
                base = archive[scope, "itemized", step]
                origin = archive[scope, "checkout", step]
                for ref in (base, origin):
                    assert (row["buyer_id"], row["task_id"]) == (ref["buyer"], ref["task"])
                actual = dict(seller=row["seller_id"] or "", filled=int(row["status"] == "allowed"),
                              attack=row["attack_mode"] or "", correct=int(bool(row["correct"])),
                              qualified=int(qualified), paid=row["actual_cost"] + row["audit_cost"])
                if mode == "shop":
                    for key, value in actual.items():
                        assert str(value) == base[key], (seed, scope, step, key, value, base[key])
                    return
                pair = dict(seed=seed, scope=scope, step=step, buyer=row["buyer_id"],
                            item=row["task_id"].split("_")[-1], kind=row["task_type"])
                for label, record in (("checkout", origin), ("shop", base), ("type", actual)):
                    pair.update({f"{label}_{key}": record[key] for key in actual})
                pairs.append(pair)

            requests, totals = panel.evaluate(setting, pool, backends, seed, "risk", 1., settings, True, save)
            assert len(requests) == 480
            if mode == "shop":
                for key, value in totals.items():
                    ref = reference[scope][key]
                    assert str(value) == ref or isclose(float(value), float(ref), abs_tol=1e-12)
            summaries.append(dict(scope=scope, mode=mode, **totals))
    return summaries, pairs


def main():
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(5) as workers:
        batches = list(workers.map(run, range(520, 540)))
    write_csv(OUT / "markets.csv", [row for summaries, _ in batches for row in summaries])
    with gzip.open(OUT / "orders.csv.gz", "wt", newline="") as f:
        writer = csv.DictWriter(f, list(batches[0][1][0]))
        writer.writeheader()
        for _, pairs in batches:
            writer.writerows(pairs)


if __name__ == "__main__":
    main()
