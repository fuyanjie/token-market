"""Pair two archived reputation rules with type accuracy plus delivered shop audit evidence."""
import csv
import gzip
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from type_receipts import OUT as SOURCE, panel, prepare_panel, read, write_csv
from run_buyer_receipts import AuditInbox

OUT = SOURCE.parent / "fulfillment"


def run(job):
    seed, rows, reference = job
    cfg, pool, backends, settings = prepare_panel()
    cfg["seller_contracts"]["quote_input_fee"] = True
    summaries, events = [], []
    for scope in ("all", "qwen"):
        sellers = [s for s in cfg["sellers"] if scope == "all" or s["backend"] == "local_hf"]
        for mode in ("shop", "type", "split"):
            inbox = AuditInbox(seed) if mode == "split" else None
            setting = dict(cfg, sellers=sellers, market=dict(cfg["market"], risk_receipts_by_type=mode != "shop"))

            def save(i, row, qualified):
                pair = rows[scope, i]
                owner, sid = row["buyer_id"], row["seller_id"] or ""
                assert (owner, row["task_id"].split("_")[-1], row["task_type"]) == (
                    pair["buyer"], pair["item"], pair["kind"])
                trade = dict(seller=sid, filled=int(row["status"] == "allowed"), attack=row["attack_mode"] or "",
                             correct=int(bool(row["correct"])), qualified=int(qualified),
                             paid=row["actual_cost"] + row["audit_cost"])
                if inbox is None:
                    for k, v in trade.items():
                        assert str(v) == pair[mode + "_" + k], (seed, scope, mode, i, k)
                    return
                pair.update({"split_" + k: v for k, v in trade.items()})
                pair.update(audited=int(row["audited"]), cross=int(bool(row["cross_border"])),
                            identity=row["swap_detected"], length=row["theft_detected"])
                for label, shop in (("chosen", sid), ("type_baseline", pair["type_seller"])):
                    pair[label + "_received"] = inbox.count[owner, shop]
                    pair[label + "_flags"] = inbox.flags[owner, shop]

            req, totals = panel.evaluate(setting, pool, backends, seed, "risk", 1., settings, True, save,
                                         audit_inbox=inbox)
            assert len(req) == 480
            summaries.append(dict(scope=scope, mode=mode, **totals))
            if inbox is None:
                assert all(str(v) == reference[scope, mode][k] for k, v in totals.items())
            else:
                events.extend(dict(seed=seed, scope=scope, **event) for event in inbox.delivered)
    return summaries, list(rows.values()), events


def main():
    rows, refs = defaultdict(dict), defaultdict(dict)
    for r in read(SOURCE / "orders.csv.gz"):
        rows[int(r["seed"])][r["scope"], int(r["step"])] = r
    for r in read(SOURCE / "markets.csv"):
        refs[int(r["seed"])][r["scope"], r["mode"]] = r
    with ProcessPoolExecutor(5) as workers:
        batches = list(workers.map(run, [(seed, rows[seed], refs[seed]) for seed in range(520, 540)]))
    OUT.mkdir(exist_ok=True)
    write_csv(OUT / "markets.csv", [r for totals, _, _ in batches for r in totals])
    write_csv(OUT / "delivered.csv", [r for _, _, events in batches for r in events])
    with gzip.open(OUT / "orders.csv.gz", "wt", newline="") as f:
        writer = csv.DictWriter(f, list(batches[0][1][0]))
        writer.writeheader()
        for _, trades, _ in batches:
            writer.writerows(trades)


if __name__ == "__main__":
    main()
