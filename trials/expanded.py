"""Paid-token and final-visible-token sensitivity, separate from the 256 contract bank.
Run only a new direct request that actually exhausted its budget. Do not splice
generations with different batch shapes. All counterfactual limits use one long stream.
"""

from pathlib import Path
import time, json
from trials.jobs import collect, jobs
from trials.paths import records, OPEN
from trials.service import ids
from trials.backend import Service
from market82.catalog import CONTEXT


def storage(m, s, part="0/1"):
    assert s in OPEN and s != "train"
    extra = "" if part == "0/1" else "." + part.replace("/", "of")
    return Path("bank", f"{s}.{m}.direct1024{extra}.jsonl")


def load_long(m, s, part="0/1"):
    out = {}
    files = (
        sorted(Path("bank").glob(f"{s}.{m}.direct1024*.jsonl"))
        if part == "0/1"
        else [storage(m, s), storage(m, s, part)]
    )
    for f in files:
        if f.exists():
            for r in records(f):
                assert r["model"] == m and r["card"] not in out
                out[r["card"]] = r
    return out


def expand(t, m, a, batcher):
    import torch

    runner = None
    sh, n = map(int, a.part.split("/"))
    assert 0 <= sh < n
    for s in a.splits:
        assert s in ("develop", "confirm")
        data = collect(s, [m])
        existing = load_long(m, s, a.part)
        need = []
        requests = [r for r in jobs(s, ["first"], m) if r["role"] == "direct"]
        assert len(requests) == 240
        for i, r in enumerate(requests):
            if i % n != sh:
                continue
            base = data[m, r["prompt"], 256]
            assert base["out"] == len(base["ids"])
            if base["out"] == 256 and r["card"] not in existing:
                r["ids"] = ids(t, r["prompt"])
                assert len(r["ids"]) == base["inp"] and len(r["ids"]) + 1024 <= CONTEXT[m]
                need.append(r)
        groups = list(batcher(need, a))
        print("expanding", m, s, len(need), len(groups), flush=True)
        if not need:
            continue
        if runner is None:
            runner = Service(m, t, a)
        started = time.monotonic()
        with storage(m, s, a.part).open("a") as f:
            for i, b in enumerate(groups):
                try:
                    seqs, sec = runner.make([r["ids"] for r in b], 1024)
                except torch.cuda.OutOfMemoryError:
                    if len(b) == 1:
                        raise
                    torch.cuda.empty_cache()
                    half = len(b) // 2
                    groups.extend([b[:half], b[half:]])
                    print("subdivide", m, s, len(b), flush=True)
                    continue
                for r, y in zip(b, seqs, strict=True):
                    out = next((h for h, z in enumerate(y) if z in runner.stop), len(y))
                    same = data[m, r["prompt"], 256]["ids"] == y[: min(256, out)]
                    q = dict(
                        card=r["card"],
                        model=m,
                        x=len(r["ids"]),
                        ids=y[:out],
                        prefix=int(same),
                        batch=len(b),
                        batch_sec=sec,
                    )
                    print(json.dumps(q, separators=(",", ":")), file=f)
                f.flush()
                print(
                    s,
                    m,
                    i + 1,
                    len(groups),
                    len(b),
                    len(seqs[0]),
                    round(sec, 2),
                    round(time.monotonic() - started, 2),
                    flush=True,
                )
    print("expanded", m, a.part, flush=True)
