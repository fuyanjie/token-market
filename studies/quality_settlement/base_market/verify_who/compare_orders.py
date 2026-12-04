"""Join two completed order logs and recover listings and prior public feedback."""
import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[3]
sys.path.insert(0, str(SOURCE))
from tokenmarket.config import load_config
from tokenmarket.roster import materialize

ARMS = ("random", "decision_value")


def read_logs():
    runs = {arm: {} for arm in ARMS}
    with gzip.open(HERE / "orders.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["policy"] not in runs:
                continue
            key = int(r["seed"]), int(r["step"])
            arm = runs[r["policy"]]
            assert key not in arm
            arm[key] = r
    assert set(runs[ARMS[0]]) == set(runs[ARMS[1]]) == {
        (s, i) for s in range(720, 740) for i in range(480)}
    return runs


def load_difficulties(seed):
    results = HERE.parent / "results"
    schema = json.loads((results / "schema.json").read_text())
    with gzip.open(results / f"orders_{seed}.jsonl.gz", "rt") as f:
        records = {}
        for line in f:
            data = json.loads(line)
            if data[0] != "reference":
                break
            record = dict(zip(schema, data))
            records[record["task_id"]] = str(record["difficulty"])
    assert len(records) == 480
    return records


def enrich(run, seed, roster, buyers, budgets, fees, calibration, difficulties):
    pending = defaultdict(list)
    observed = Counter()
    billed = defaultdict(float)
    held_by_buyer = Counter()
    batch = []
    public_paid = 0.
    fee, audit_fee = fees
    for step in range(480):
        r = run[seed, step]
        for sid, kind in pending.pop(step, []):
            observed[sid] += 1
            observed[sid, kind] += 1
        sid = r["seller"]
        fill = int(r["filled"])
        country = buyers[r["buyer"]]
        seller = roster[sid] if fill else {}
        dest = seller.get("jurisdiction", "")
        if fill:
            assert (r["cross"] == "True") == (dest != country)
            assert float(r["price"]) == seller["price_per_1k"]
        paid = sum(float(r[k]) for k in ("purchase", "audit", "verify"))
        if r["receipt"]:
            ready = max(int(r["close"]) + 1, int(r["receipt"]))
            pending[ready].append((sid, r["kind"]))
        public_free = calibration["K"] - public_paid - min(2, len(batch)) * fee
        buyer_free = budgets[r["buyer"]] - billed[r["buyer"]] - held_by_buyer[r["buyer"]] * fee
        cap = calibration["cap95"][difficulties[r["task"]]]
        pool_short = public_free + 1e-10 < cap + audit_fee + (fee if len(batch) < 2 else 0)
        buyer_short = buyer_free + 1e-10 < cap + audit_fee + fee
        assert not fill or (not pool_short and not buyer_short)
        yield dict(pool_short=int(pool_short), buyer_short=int(buyer_short), pool_free=public_free,
                   seller=sid, dest=dest, market=("cross" if country != dest else "home") if fill else "",
                   model=seller.get("claimed_model", "").split("/")[-1], country=country,
                   price=float(r["price"]), spend=paid, service=float(r["purchase"]),
                   filled=fill, correct=int(r["correct"]), clean=int(r["clean"]), attack=r["attack"],
                   prior_n=observed[sid] if fill else "", prior_type=observed[sid, r["kind"]] if fill else "")
        if fill:
            immediate = float(r["purchase"]) + float(r["audit"])
            public_paid += immediate
            billed[r["buyer"]] += immediate
            batch.append(r)
            held_by_buyer[r["buyer"]] += 1
            if len(batch) == 10:
                for ticket in batch:
                    assert int(ticket["close"]) == step
                    charge = float(ticket["verify"])
                    public_paid += charge
                    billed[ticket["buyer"]] += charge
                batch.clear()
                held_by_buyer.clear()


def main():
    cfg = load_config(str(SOURCE / "configs/v1.0/scale.yaml"))
    cfg["roster"]["resample_per_seed"] = True
    buyers = {b["id"]: b["jurisdiction"] for b in cfg["buyers"]}
    budgets = {b["id"]: b["budget"] * cfg["market"]["budget_multiplier"] for b in cfg["buyers"]}
    calibration = json.loads((HERE.parent / "results/calibration.json").read_text())
    fees = (.05 * calibration["u"], cfg["market"]["audit"]["cost"])
    runs = read_logs()
    with gzip.open(HERE / "random_vs_decision_orders.csv.gz", "wt") as f:
        writer = None
        for seed in range(720, 740):
            roster = {s["id"]:s for s in materialize(cfg, seed)["sellers"]}
            difficulties = load_difficulties(seed)
            streams = [enrich(runs[a], seed, roster, buyers, budgets, fees, calibration, difficulties)
                       for a in ARMS]
            for step, (r, d) in enumerate(zip(*streams)):
                old, new = [runs[a][seed, step] for a in ARMS]
                assert all(old[k] == new[k] for k in ("task", "kind", "buyer"))
                if r["filled"] and d["filled"]:
                    flow = "same" if r["seller"] == d["seller"] else "switch"
                else:
                    flow = "random_only" if r["filled"] else "decision_only" if d["filled"] else "neither"
                row = dict(seed=seed, step=step, task=old["task"], kind=old["kind"], buyer=old["buyer"],
                           origin=r["country"], flow=flow, delta=d["clean"]-r["clean"])
                for prefix, source in (("r_", r), ("d_", d)):
                    row.update({prefix+k:v for k,v in source.items() if k != "country"})
                if writer is None:
                    writer = csv.DictWriter(f, row)
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    main()
