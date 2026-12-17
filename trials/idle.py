"""Run one CPU replay on available physical cores of the research container."""

import os
import sys
import time
from pathlib import Path

GROUP = Path("/sys/fs/cgroup")
relative = Path("/proc/self/cgroup").read_text().split("::")[-1].strip().lstrip("/")
if (GROUP / relative / "cpu.stat").is_file():
    GROUP = GROUP / relative


def reading():
    ticks = {}
    for row in Path("/proc/stat").read_text().splitlines():
        if row.startswith("cpu") and row[3:4].isdigit():
            fields = row.split()
            ticks[int(fields[0][3:])] = list(map(int, fields[1:9]))
    group = GROUP / "cpu.stat"
    usage = int(group.read_text().split()[1]) if group.exists() else 0
    return ticks, usage, time.monotonic()


def free(count):
    a, u, t = reading()
    time.sleep(3)
    b, v, end = reading()
    load = (v - u) / (end - t) / 1e6
    quota = (GROUP / "cpu.max").read_text().split() if (GROUP / "cpu.max").exists() else ["max"]
    permitted = os.sched_getaffinity(0)
    idle = []
    for i in sorted(permitted):
        delta = [r - l for l, r in zip(a[i], b[i])]
        if delta[3] > 0.95 * sum(delta):
            idle.append(i)
    cores = []
    for i in idle:
        sibs = Path(f"/sys/devices/system/cpu/cpu{i}/topology/thread_siblings_list").read_text()
        pair = [int(x) for x in sibs.strip().split(",")]
        if i == min(pair) and set(pair) <= set(idle):
            cores.append(i)
    print(f"{len(cores)} idle physical cores, group load {load:.2f} CPUs", flush=True)
    if len(cores) < count or (quota[0] != "max" and load + count >= int(quota[0]) / int(quota[1])):
        raise SystemExit("insufficient idle cores")
    return cores[-count:]


if __name__ == "__main__":
    cpus = free(int(sys.argv[1]))
    print("Using", cpus, flush=True)
    os.sched_setaffinity(0, cpus)
    os.nice(15)
    os.execvp(sys.argv[2], sys.argv[2:])
