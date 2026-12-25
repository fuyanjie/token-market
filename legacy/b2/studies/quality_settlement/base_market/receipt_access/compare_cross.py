"""Pair the existing private/public order logs; sellers are identified within seed."""
import csv
import gzip
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verify_who"))
from compare_orders import SOURCE, load_config, materialize
from tokenmarket.tasks import build_task_pool

ARMS = ("private", "public")


def main():
    runs = {a: {} for a in ARMS}
    with gzip.open(HERE / "orders.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if r["policy"] in runs:
                group = runs[r["policy"]]
                key = int(r["seed"]), int(r["step"])
                assert key not in group
                group[key] = r
    keys = {(s, i) for s in range(720, 740) for i in range(480)}
    assert all(set(g) == keys for g in runs.values())
    cfg = load_config(str(SOURCE / "configs/v1.0/scale.yaml"))
    cfg["roster"]["resample_per_seed"] = True
    tasks = {t.task_id:t for t in build_task_pool(cfg)}
    with gzip.open(HERE / "private_public_paired.csv.gz", "wt") as f:
        writer = None
        for seed in range(720, 740):
            sellers = {s["id"]:s for s in materialize(cfg, seed)["sellers"]}
            for step in range(480):
                a,b = (runs[arm][seed,step] for arm in ARMS)
                assert all(a[k] == b[k] for k in ("buyer","buyer_country","task","kind"))
                task = tasks[a["task"].split("_")[-1]]
                assert task.task_type == a["kind"]
                out = dict(seed=seed,step=step,task=a["task"],pool=task.task_id,question=task.question,
                           kind=task.task_type,difficulty=task.difficulty,buyer=a["buyer"],origin=a["buyer_country"])
                for arm,r in zip(ARMS,(a,b)):
                    state = "unfilled"
                    model = ""
                    if int(r["filled"]):
                        seller = sellers[r["seller"]]
                        assert seller["jurisdiction"] == r["seller_country"] and seller["price_per_1k"] == float(r["price"])
                        cross = r["buyer_country"] != r["seller_country"]
                        assert cross == (r["cross"] == "True")
                        state = "cross" if cross else "domestic"
                        model = seller["claimed_model"].split("/")[-1]
                    out[arm+"_state"] = state
                    out[arm+"_model"] = model
                    for k in ("seller","seller_country","clean","correct","attack","price","purchase","other_labels","changed","private_choice"):
                        out[arm+"_"+k] = r[k]
                both = out["private_state"] == out["public_state"] == "cross"
                out["switched_cross"] = int(both and a["seller"] != b["seller"])
                out["cross_fill_delta"] = int(out["public_state"]=="cross") - int(out["private_state"]=="cross")
                out["cross_clean_delta"] = int(b["clean"])*(out["public_state"]=="cross") - int(a["clean"])*(out["private_state"]=="cross")
                if writer is None:
                    writer=csv.DictWriter(f,out)
                    writer.writeheader()
                writer.writerow(out)


def export_switches():
    per_task = defaultdict(Counter)
    dual = Counter()
    with gzip.open(HERE / "private_public_paired.csv.gz", "rt") as f, (HERE / "cross_switch_losses.csv").open("w") as lost:
        reader = csv.DictReader(f)
        writer = csv.DictWriter(lost, reader.fieldnames)
        writer.writeheader()
        for r in reader:
            if r["private_state"] == r["public_state"] == "cross":
                dual[r["seed"]] += int(r["cross_clean_delta"])
            if r["switched_cross"] != "1":
                continue
            g = per_task[r["kind"],r["pool"],r["question"]]
            delta = int(r["cross_clean_delta"])
            g["switches"] += 1
            g["gains"] += delta == 1
            g["losses"] += delta == -1
            if delta == -1:
                writer.writerow(r)
    with (HERE / "cross_pairs.csv").open() as f:
        for r in csv.DictReader(f):
            if (r["left"],r["right"]) == ARMS:
                assert dual[r["seed"]] == int(r["both_cross"])
    with (HERE / "cross_switch_tasks.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(("kind","pool","question","switches","gains","losses","net"))
        for (kind,pool,q),g in sorted(per_task.items()):
            writer.writerow((kind,pool,q,g["switches"],g["gains"],g["losses"],g["gains"]-g["losses"]))


if __name__=="__main__":
    main()
    export_switches()
