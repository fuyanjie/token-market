"""Check every hard-order candidate using private delivered audits in two paired batches."""
import argparse
import csv
import gzip
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

from hard_switch import AuditInbox, OUT as SOURCE, panel, prepare_panel, read, write_csv

OUT = SOURCE.parent / "hard_first"
SEEDS = {"original": range(520, 540), "fresh": range(62000, 62020)}


def run(job, *, logic_panel=False, arithmetic_panel=False, shared=False, warnings_only=False):
    seed, archive, references, equal = job
    cfg, pool, backends, settings = prepare_panel()
    cfg["seller_contracts"]["quote_input_fee"] = True
    cfg["market"].update(risk_receipts_by_type=True, hard_switch_risk=True)
    markets, receipts, decisions = [], [], []
    pairs = {}
    for scope in ("all", "qwen"):
        sellers = [s for s in cfg["sellers"] if scope == "all" or s["backend"] == "local_hf"]
        for mode in (("old", "wide", "new") if logic_panel else ("old", "new")):
            if warnings_only and mode != "new":
                continue
            kinds = {"new": "logic"} if logic_panel else {}
            if arithmetic_panel:
                kinds = {"old": "logic", "new": ("logic", "arithmetic")}
            inbox = AuditInbox(seed, check_all_hard=equal or mode == "new",
                               preserve_equal=equal and (mode != "old" or arithmetic_panel),
                               equal_kind=kinds.get(mode), shared=shared,warnings_only=warnings_only)

            def save(i, row, qualified):
                index = scope, i
                request = dict(seed=seed, scope=scope, step=i, buyer=row["buyer_id"],
                               item=row["task_id"].split("_")[-1], kind=row["task_type"],
                               difficulty=row["difficulty"], sensitivity=row["sensitivity"])
                if mode == "old" or warnings_only:
                    pairs[index] = request.copy()
                pair = pairs[index]
                assert all(pair[k] == v for k, v in request.items())
                trade = dict(seller=row["seller_id"] or "", filled=int(row["status"]=="allowed"),
                             attack=row["attack_mode"] or "", correct=int(bool(row["correct"])),
                             qualified=int(qualified), paid=row["actual_cost"]+row["audit_cost"])
                audit = dict(audited=int(row["audited"]), cross=int(bool(row["cross_border"])),
                             identity=row["swap_detected"], length=row["theft_detected"])
                if mode == "old" and archive:
                    baseline = archive[index]
                    assert all(baseline[k] == str(request[k]) for k in ("buyer","item","kind","difficulty"))
                    assert all(baseline[("new_" if equal else "hard_")+k] == str(v) for k,v in trade.items())
                    assert all(baseline[("new_" if equal else "")+k] == ("" if v is None else str(v)) for k,v in audit.items())
                if shared or warnings_only:
                    n,f,h,j = inbox.evidence(request["buyer"],trade["seller"])
                    trade.update(receipts=n,flags=f,hard=h,hard_flags=j,status_hint="unknown" if not n else "warning" if f else "checked")
                if warnings_only:
                    trade.update(external=inbox.public_flags[trade["seller"]]-f)
                    if trade["external"]:trade["status_hint"]="warning"
                trade.update(audit, expected=row["expected_cost"], reason=row["rule_id"])
                pair.update({mode+"_"+k:v for k,v in trade.items()})

            req, totals = panel.evaluate(dict(cfg, sellers=sellers),pool,backends,seed,"risk",1.,settings,True,
                                        save,audit_inbox=inbox)
            assert len(req) == 480
            if mode == "old" and references:
                assert all(str(v)==references[scope][k] for k,v in totals.items())
            markets.append(dict(scope=scope,mode=mode,**totals))
            if shared or warnings_only:
                receipts.extend(dict(scope=scope,seed=seed,mode=mode,**e) for e in inbox.delivered)
            elif mode == "new":
                receipts.extend(dict(scope=scope,seed=seed,**e) for e in inbox.delivered)
                decisions.extend(dict(scope=scope,seed=seed,**e) for e in inbox.reconsidered)
    return markets, list(pairs.values()), receipts, decisions


def main(batch, equal=False):
    source = OUT/"fresh" if equal else SOURCE
    seeds = (range(62000,62020) if batch=="original" else range(63000,63020)) if equal else SEEDS[batch]
    orders, refs = defaultdict(dict),defaultdict(dict)
    if batch == "original":
        for r in read(source/"orders.csv.gz"):
            orders[int(r["seed"])][r["scope"],int(r["step"])] = r
        for r in read(source/"markets.csv"):
            if r["mode"]==("new" if equal else "hard"):
                refs[int(r["seed"])][r["scope"]] = r
        assert all(len(orders[i])==960 and len(refs[i])==2 for i in seeds)
    with ProcessPoolExecutor(5) as workers:
        runs = list(workers.map(run,[(i,orders[i],refs[i],equal) for i in seeds]))
    dest = (OUT.parent/"equal_order" if equal else OUT)/batch
    dest.mkdir(exist_ok=True,parents=True)
    for col, name in ((0,"markets"),(2,"delivered"),(3,"decisions")):
        write_csv(dest/(name+".csv"),[r for run in runs for r in run[col]])
    with gzip.open(dest/"orders.csv.gz","wt",newline="") as stream:
        writer = csv.DictWriter(stream, list(runs[0][1][0]))
        writer.writeheader()
        for result in runs:
            writer.writerows(result[1])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", choices=SEEDS)
    parser.add_argument("--equal", action="store_true")
    args = parser.parse_args()
    main(args.batch, args.equal)
