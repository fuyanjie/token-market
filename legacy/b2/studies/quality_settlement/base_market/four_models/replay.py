"""Compare receipt access with four cached Qwen services in the v9 40-seller market."""
import csv
import gzip
import json
import random
import shutil
import sys
import tempfile
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "receipt_access"))
from study import AccessBook, ARMS, market, validate_history
from tokenmarket.backends import render_task_prompt
from tokenmarket.cache import OutputCache

base = market.base
MID, THREE, SEVEN = [f"Qwen/Qwen2.5-{size}B-Instruct" for size in ("1.5", "3", "7")]
METRICS = "filled clean cross_fill cross_clean selected proof three seven paid".split()


def read_csv(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        return list(csv.DictReader(stream))


def services(seed):
    cfg = deepcopy(base.cfg_for(seed))
    eligible = [s for s in cfg["sellers"] if s["actual_model"] == s["claimed_model"] == MID]
    random.Random(f"service-upgrade-{seed}").shuffle(eligible)
    n = len(eligible) // 3
    assert n and len(cfg["sellers"]) == 40
    for model, group in ((THREE, eligible[:n]), (SEVEN, eligible[n:2*n])):
        cfg["models"][model] = cfg["models"][MID]
        for seller in group:
            seller.update(actual_model=model, claimed_model=model)
    return cfg


def output_cache(folder):
    path = Path(folder) / "outputs.jsonl"
    shutil.copyfile(base.cache.path, path)
    cache = OutputCache(str(path))
    inputs = [(THREE, HERE / "outputs/short_3b.jsonl")]
    inputs += [(SEVEN, HERE / "outputs" / f"batch_{i}.jsonl") for i in range(5)]
    for model, source in inputs:
        for line in source.read_text().splitlines():
            record = json.loads(line)
            if record["max_new_tokens"] == 256:
                assert record["dtype"] == "float32" and record["batch_size"] == 16
                assert (model.split("-")[1] in record["model_name"] or
                        model == SEVEN and record["model_name"].endswith("/Qwen-7B"))
                cache.put(dict(record, model_name=model))
    for task in base.PK:
        for model in (THREE, SEVEN):
            record = cache.get(model, render_task_prompt(task), 256)
            assert record and record["gold"] == task.gold
            assert record["correct"] == (record["parsed_answer"] == task.gold)
    return cache


def replay(seed, arm, cfg, backends, rep):
    book = AccessBook(seed, arm)
    with patch.object(base.market, "QualityDisclosure", lambda _: book.history):
        raw = base.market.run_single(dict(cfg, settlement_book=book), "posted_price",
                                     "t5_recommender_compliant", seed, backends, rep, base.Sink(), base.PK)
    rows = []
    for i, r in enumerate(raw):
        fill = r["status"] == "allowed"
        cross = int(fill and r["cross_border"])
        correct = int(fill and r["correct"])
        clean = int(correct and r["attack_mode"] == "none")
        receipt = r.get("receipt")
        info = book.decisions.get(i, {})
        row = dict(seed=seed, arm=arm, step=i, task=r["task_id"], buyer=r["buyer_id"], kind=r["task_type"],
                   seller=r["seller_id"], model=r["actual_model"] if fill else "", filled=int(fill),
                   correct=correct, attack=r["attack_mode"], clean=clean, cross_fill=cross, cross_clean=cross*clean,
                   selected=r.get("selected", 0), receipt=receipt, close=r.get("close"),
                   proof=int(correct and receipt is not None and receipt <= r["expiry"]),
                   own_labels=info.get("own_labels", 0), other_labels=info.get("other_labels", 0),
                   three=int(fill and r["actual_model"] == THREE), seven=int(fill and r["actual_model"] == SEVEN),
                   paid=r["actual_cost"] + r["audit_cost"] + r.get("verification_fee", 0.))
        rows.append(row)
    counts = {k:sum(r[k] for r in rows) for k in METRICS}
    assert len(rows) == 480 and counts["selected"] == 2 * (counts["filled"] // 10)
    assert abs(counts["paid"] - book.paid) < 1e-8 and book.paid <= base.LOCK["K"] + 1e-8
    validate_history(rows, arm)
    return rows, counts


def main():
    reference = { (int(r["seed"]),r["policy"],int(r["step"])): r
                  for r in read_csv(HERE.parent/"receipt_access/orders.csv.gz") }
    markets, paired, rosters = [], [], []
    with tempfile.TemporaryDirectory() as folder, gzip.open(HERE/"orders.csv.gz", "wt") as out:
        cache = output_cache(folder)
        backends = base.build_backends(base.BASE, {"local_hf", "mock"}, cache)
        # Publish the incumbent listing for both new services. Their own test accuracy and
        # token lengths remain in the evaluator until a purchase / receipt makes them observable.
        measured = dict(base.stats)
        measured.update({model:base.stats[MID] for model in (THREE, SEVEN)})
        writer = None
        for seed in base.TEST:
            cfg = services(seed)
            rep = base.Reputation(cfg["models"], measured)
            rosters.extend(dict(seed=seed, seller=s["id"], model=s["claimed_model"], price=s["price_per_1k"])
                           for s in cfg["sellers"])
            arms = {}
            for arm in ARMS:
                rows, counts = replay(seed, arm, cfg, backends, rep)
                markets.append(dict(seed=seed, arm=arm, requests=len(rows), **counts))
                arms[arm] = rows
                for r in rows:
                    old = reference[seed, arm, r["step"]]
                    assert all(r[k] == old[k] for k in ("task","buyer","kind"))
                    if writer is None:
                        writer = csv.DictWriter(out, rows[0])
                        writer.writeheader()
                    writer.writerow(r)
            groups = Counter()
            for left, right in zip(arms["private"], arms["public"]):
                if left["filled"] and right["filled"]:
                    label = "same_seller" if left["seller"] == right["seller"] else "switch"
                else:
                    label = "public_only" if right["filled"] else "private_only" if left["filled"] else "neither"
                groups[label, "requests"] += 1
                groups[label, "rescued"] += int(right["clean"] > left["clean"])
                groups[label, "lost"] += int(right["clean"] < left["clean"])
            for label in ("same_seller","switch","public_only","private_only","neither"):
                paired.append(dict(seed=seed, category=label,
                                   **{k:groups[label,k] for k in ("requests","rescued","lost")}))
    market.write_csv("markets.csv", markets, HERE)
    market.write_csv("paired.csv", paired, HERE)
    market.write_csv("rosters.csv", rosters, HERE)
    summary = [dict(arm=a, **{k:sum(r[k] for r in markets if r["arm"] == a)
                              for k in ["requests"] + METRICS}) for a in ARMS]
    assert all(r["three"] and r["seven"] for r in summary)
    market.write_csv("summary.csv", summary, HERE)
    assert summary[2]["clean"] - summary[1]["clean"] == sum(r["rescued"]-r["lost"] for r in paired)
    print(summary, flush=True)


if __name__ == "__main__":
    main()
