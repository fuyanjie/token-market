"""Run disjoint seed shards of the expanded panels. Store per-seed tables and host accounting."""
import argparse
import csv
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONPATH=str(ROOT))


def available():
    def sample():
        with open("/proc/stat") as stream:
            fields = list(map(int, stream.readline().split()[1:9]))
        return sum(fields), fields[3]
    total, idle = sample()
    time.sleep(.6)
    end, free = sample()
    idle_fraction = (free-idle) / (end-total)
    cores = sorted(os.sched_getaffinity(0))
    limit = max(1, int(len(cores) * (idle_fraction-.15)))
    os.sched_setaffinity(0, cores[:limit])
    return len(cores), idle_fraction, limit


def run(label, args, cwd, log):
    start = time.monotonic()
    with log.open("w") as out:
        subprocess.run([sys.executable, *map(str, args)], cwd=cwd, env=ENV,
                       stdout=out, stderr=subprocess.STDOUT, check=True)
    return dict(job=label, seconds=round(time.monotonic()-start, 3))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", choices=["117","14.3"], required=True)
    ap.add_argument("--subjects", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    subjects = a.subjects.resolve()
    cores, idle, limit = available()
    jobs = []
    seeds = list(range(520,536) if a.host == "117" else range(536,540))
    (out.parent/"extended").mkdir(exist_ok=True)
    for seed in seeds:
        jobs.append((f"extended94_{seed}",["scripts/run_market82_buyer_strategies.py","--shops",94,"--seeds",seed,"--extended"],ROOT,out.parent/"extended"/f"{seed}.csv"))
        for size in (82,94):
            name = f"buyers{size}_{seed}"
            jobs.append((name, ["scripts/run_market82_buyer_strategies.py","--shops",size,"--seeds",seed],ROOT,out/(name+".csv")))
        name = f"countries_{seed}"
        jobs.append((name,["scripts/run_country_market.py","--seeds",seed,"--out",out/name],ROOT,out/(name+".log")))
    if a.host == "117":
        for name, script, extra in [
                ("tiers","scripts/run_tier_contracts.py",["--out",out/"tiers"]),
                ("contracts","scripts/run_seller_contracts.py",[]),
                ("screen_all","scripts/run_market82_buyers.py",["--scope","all"]),
                ("screen_premium","scripts/run_market82_buyers.py",["--scope","premium"])]:
            jobs.append((name,[script,*extra],ROOT,out/(name+".log")))
        (ROOT/"results/seller_contracts82").mkdir(parents=True,exist_ok=True)
    else:
        def subject_suite():
            entries=[("", "evaluate.py"),("evidence_detail","score.py"),("paired_history","replay.py"),
                     ("stance_swap","score.py"),("subtle_swap","score.py"),("code_delivery","judge.py"),("code_orders","settle.py")]
            elapsed=0
            for group, script in entries:
                record=run(group or "subjects",[script],subjects/group,out/((group or "subjects")+".log"))
                elapsed+=record["seconds"]
                dest=out/"subjects"/group
                dest.mkdir(parents=True,exist_ok=True)
                for path in (subjects/group).glob("*.csv"):
                    shutil.copy2(path,dest/path.name)
            return dict(job="subjects_and_deliverables",seconds=round(elapsed,3))
    completed=[]
    failures={}
    with ThreadPoolExecutor(max_workers=limit) as workers:
        pending={workers.submit(run,*job):job[0] for job in jobs}
        if a.host=="14.3":
            pending[workers.submit(subject_suite)]="subjects_and_deliverables"
        for future in as_completed(pending):
            label=pending[future]
            try:
                completed.append(future.result())
            except Exception as exc:
                failures[label]=str(exc)
            print(label,"failed" if label in failures else "ok",flush=True)
    if a.host=="117":
        shutil.copytree(ROOT/"results/seller_contracts82",out/"seller_contracts82",dirs_exist_ok=True)
    (out/"run.json").write_text(json.dumps(dict(host=socket.gethostname(),host_label=a.host,seeds=seeds,
        cores=cores,initial_cpu_idle=idle,worker_limit=limit,completed=completed,failures=failures),indent=2))
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
