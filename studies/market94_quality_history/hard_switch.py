"""Pair shop-wide risk with a same-difficulty evidence rule for hard-order replacements."""
import csv
import gzip
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from fulfillment import AuditInbox, OUT as SOURCE, panel, prepare_panel, read, write_csv

OUT = SOURCE.parent / "hard_switch"


def run(job):
    seed, archived, references = job
    cfg, pool, backends, settings = prepare_panel()
    cfg["seller_contracts"]["quote_input_fee"] = True
    totals, pairs, receipts, decisions = [], [], [], []
    for scope in ("all", "qwen"):
        sellers = [s for s in cfg["sellers"] if scope == "all" or s["backend"] == "local_hf"]
        for mode in ("split", "hard"):
            inbox = AuditInbox(seed)
            market = dict(cfg["market"], risk_receipts_by_type=True, hard_switch_risk=mode == "hard")
            setting = dict(cfg, sellers=sellers, market=market)

            def save(i, row, qualified):
                ref = archived[scope, i]
                assert (row["buyer_id"], row["task_id"].split("_")[-1], row["task_type"]) == (
                    ref["buyer"], ref["item"], ref["kind"])
                trade = dict(seller=row["seller_id"] or "", filled=int(row["status"] == "allowed"),
                             attack=row["attack_mode"] or "", correct=int(bool(row["correct"])),
                             qualified=int(qualified), paid=row["actual_cost"] + row["audit_cost"])
                audit = dict(audited=int(row["audited"]), cross=int(bool(row["cross_border"])),
                             identity=row["swap_detected"], length=row["theft_detected"])
                if mode == "split":
                    for k, value in trade.items():
                        assert str(value) == ref["split_"+k], (seed, scope, i, k)
                    for k, value in audit.items():
                        assert ("" if value is None else str(value)) == ref[k]
                    return
                pair = {k: ref[k] for k in ("seed","scope","step","buyer","item","kind")}
                pair.update(difficulty=row["difficulty"], **audit)
                for k, value in trade.items():
                    pair["type_"+k] = ref["type_"+k]
                    pair["split_"+k] = ref["split_"+k]
                    pair["hard_"+k] = value
                pairs.append(pair)

            requests, result = panel.evaluate(setting,pool,backends,seed,"risk",1.,settings,True,save,
                                               audit_inbox=inbox)
            assert len(requests) == 480
            totals.append(dict(scope=scope, mode=mode, **result))
            if mode == "split":
                assert all(str(v) == references[scope][k] for k,v in result.items())
            else:
                receipts.extend(dict(scope=scope,seed=seed,**r) for r in inbox.delivered)
                decisions.extend(dict(scope=scope,seed=seed,**r) for r in inbox.reconsidered)
    return totals, pairs, receipts, decisions


def main():
    rows, refs = defaultdict(dict), defaultdict(dict)
    for r in read(SOURCE / "orders.csv.gz"):
        rows[int(r["seed"])][r["scope"],int(r["step"])] = r
    for r in read(SOURCE / "markets.csv"):
        if r["mode"] == "split":
            refs[int(r["seed"])][r["scope"]] = r
    jobs = [(seed, rows[seed], refs[seed]) for seed in range(520,540)]
    with ProcessPoolExecutor(5) as workers:
        batches = list(workers.map(run,jobs))
    OUT.mkdir(exist_ok=True)
    for col, name in ((0,"markets"),(2,"delivered"),(3,"decisions")):
        write_csv(OUT / (name+".csv"),[r for batch in batches for r in batch[col]])
    with gzip.open(OUT / "orders.csv.gz","wt",newline="") as f:
        writer = csv.DictWriter(f,list(batches[0][1][0]))
        writer.writeheader()
        for batch in batches:
            writer.writerows(batch[1])


if __name__ == "__main__":
    main()
