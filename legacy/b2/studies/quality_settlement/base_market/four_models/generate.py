"""Generate a batch of 7B outputs on the original short-task pool."""
import argparse
import os
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("repository", type=Path)
parser.add_argument("weights", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("batch", type=int, choices=range(5))
parser.add_argument("threads", type=int, default=8, nargs="?")
args = parser.parse_args()

import sys
sys.path.insert(0, str(args.repository.resolve()))
from tokenmarket.config import load_config
from tokenmarket.tasks import build_synthetic_pool
from tokenmarket.precompute import precompute
from tokenmarket.cache import OutputCache

config = load_config(str(args.repository / "configs/default.yaml"))
config["sellers"] = [dict(backend="local_hf", actual_model=str(args.weights.resolve()))]
config["backends"]["local_hf"]["num_threads"] = args.threads
pool = sorted(build_synthetic_pool(config), key=lambda t: (t.difficulty, len(t.question), t.task_id))
assert len(pool) == 80 and config["backends"]["local_hf"]["max_new_tokens"] == 256
tasks = pool[16*args.batch:16*(args.batch+1)]
print("CPU affinity:", sorted(os.sched_getaffinity(0)), flush=True)
precompute(config, OutputCache(str(args.output)), tasks)
