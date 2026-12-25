"""Pair identical requests in both rosters, with and without model-by-type evidence."""
import argparse
import csv
import gzip
import json
import math
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from history import HERE, ROOT, MODELS, questions

sys.path.insert(0, str(ROOT / "scripts"))
import run_market82_buyer_strategies as panel
from tokenmarket.backends import parse_answer
from tokenmarket.tasks import build_synthetic_pool

REGIONS = ("DE", "KR", "NZ", "CA")


def write_csv(path, records):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def disclose(directory):
    tasks = {t.task_id: t for t in questions()}
    cfg = panel.load_config(str(ROOT / "configs/seller_contracts/market94_legacy.yaml"))
    test_questions = {t.question for t in build_synthetic_pool(cfg)}
    rows = []
    for short in MODELS:
        model = "sim-fast-mock" if short == "mock" else f"Qwen/Qwen2.5-{short}B-Instruct"
        answers = [json.loads(s) for s in (directory / (short + ".jsonl")).read_text().splitlines()]
        assert len(answers) == len(tasks) == len({r["id"] for r in answers})
        counts = defaultdict(Counter)
        for r in answers:
            t = tasks[r["id"]]
            assert t.question == r["question"] and t.question not in test_questions
            assert (r["kind"], r["difficulty"], r["gold"], r["model"]) == (t.task_type, t.difficulty, t.gold, short)
            assert parse_answer(r["text"])[0] == r["answer"] and int(r["answer"] == t.gold) == r["correct"]
            counts[t.task_type].update(verified=1, correct=r["correct"])
        for kind,c in counts.items():
            assert c["verified"] == 12
            rows.append(dict(model=model, task_type=kind, **c))
    write_csv(directory / "public_counts.csv", rows)
    evidence = defaultdict(dict)
    for r in rows:
        evidence[r["model"]][r["task_type"]] = {k:r[k] for k in ("verified","correct")}
    return dict(evidence)


def seed_run(job):
    seed, out, evidence, version = job
    full = panel.materialize(panel.load_config(str(ROOT / "configs/seller_contracts/market94_legacy.yaml")))
    pool, cache, _, _ = panel.prepare(full, cache_path=str(ROOT / full["run"]["cache_file"]),log=lambda *_:None)
    backends = panel.build_backends(full, {"mock", "local_hf"}, cache)
    settings = panel.load_config(str(ROOT / "configs/buyer/purpose.yaml"))["buyer_purpose"]
    settings["deadline_ms"] = json.loads((ROOT/"results/buyer_purpose/protocol.json").read_text())["deadline_ms"]
    host = "h117" if seed < 536 else "h143"
    archive = ROOT / "results/expanded_suite" / host / "extended" / f"{seed}.csv"
    with archive.open() as f: arms=list(csv.DictReader(f))
    summaries=[]
    reference=None
    with gzip.open(out/f"{seed}-{version}.csv.gz","wt",newline="") as stream:
        writer=None
        for scope in ("all", "qwen"):
            sellers=[s for s in full["sellers"] if scope=="all" or s["backend"]=="local_hf"]
            assert len(sellers)==(94 if scope=="all" else 82)
            cfg=dict(full,sellers=sellers,model_type_history=evidence)
            for ref in arms:
                countries=Counter()
                budget,rule=float(ref["budget_multiplier"]), ref["rule"]
                def record(step,r,qualified):
                    nonlocal writer
                    sold=r["status"]=="allowed"
                    if sold:countries[r["seller_jurisdiction"]]+=1
                    row=dict(seed=seed,scope=scope,budget=budget,rule=rule,step=step,buyer=r["buyer_id"],
                             task=r["task_id"],sensitivity=r["sensitivity"],status=r["status"],seller=r["seller_id"],
                             country=r["seller_jurisdiction"],correct=int(bool(r["correct"])),qualified=int(qualified),
                             purchase=r["actual_cost"]+r["audit_cost"])
                    if writer is None:
                        writer=csv.DictWriter(stream,fieldnames=list(row));writer.writeheader()
                    writer.writerow(row)
                req, v=panel.evaluate(cfg,pool,backends,seed,rule,budget,settings,True,record)
                if reference is None:reference=req
                assert len(req)==480 and req==reference
                if scope=="all" and version=="original":
                    for k,val in v.items():
                        if str(val)!=ref[k]:
                            assert math.isclose(float(ref[k]),float(val),rel_tol=1e-12,abs_tol=1e-12),(seed,rule,k)
                assert sum(countries[c] for c in REGIONS)==v["new_destination_orders"]
                summaries.append(dict(scope=scope,disclosure=version,**v,**{c:countries[c] for c in REGIONS}))
    write_csv(out/f"{seed}-{version}.csv",summaries)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("version",choices=["original","history"])
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--history",type=Path,default=HERE/"history")
    p.add_argument("--workers",type=int,default=5)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    evidence=disclose(args.history) if args.version=="history" else {}
    with ProcessPoolExecutor(args.workers) as workers:
        list(workers.map(seed_run,[(s,args.out,evidence,args.version) for s in range(520,540)]))
