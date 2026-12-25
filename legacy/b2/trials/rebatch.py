"""Deployment reproducibility check on 4 prespecified prompts per development task type.
Same service, template and greedy mode; the only planned intervention is the batch.
Only evaluator sees final messages. No intermediate chain of thought written.
"""

from collections import defaultdict
import json, time
from trials.service import ids, visible
from trials.jobs import jobs, collect
from trials.backend import Service
from trials.paths import PRIVATE, records

POSITIONS = (1, 6, 11, 21)


def selected(m):
    groups = defaultdict(list)
    for req in jobs("develop", ["first"], m):
        if req["role"] == "direct":
            groups[req["card"].split(".")[1]].append(req)
    assert len(groups) == 10 and all(len(g) == 24 for g in groups.values())
    return [g[i] for g in groups.values() for i in POSITIONS]


def sample(t, m, a, service=None):
    assert a.splits == ["develop"] and a.part == "0/1"
    out = PRIVATE / f"one_{m}.jsonl"
    request = selected(m)
    old = collect("develop", [m])
    done = {z["card"] for z in records(out)} if out.exists() else set()
    fresh = {}
    start = time.monotonic()
    with out.open("a") as f:
        for i, r in enumerate(request):
            if r["card"] in done:
                continue
            if service is None:
                service = Service(m, t, a)
            base = old[m, r["prompt"], 256]
            seq = ids(t, r["prompt"])
            assert len(seq) == base["inp"]
            y, sec = service.make([seq], 256)
            n = next((j for j, v in enumerate(y[0]) if v in service.stop), len(y[0]))
            answer, display = visible(t, m, y[0][:n])
            if a.pair_clock:
                fresh[r["card"]] = y[0][:n]
            row = dict(
                card=r["card"],
                original=base["output"],
                one=answer,
                model=m,
                match=int(y[0][:n] == base["ids"]),
                tokens=base["out"],
                replay=n,
                seen=display,
                same=int(base["output"] == answer),
                seconds=sec,
                old_batch=base.get("batch", 0),
            )
            print(json.dumps(row, separators=(",", ":")), file=f, flush=True)
            print(
                "repeat",
                m,
                i + 1,
                len(request),
                row["match"],
                n,
                round(sec, 2),
                round(time.monotonic() - start, 2),
            )
    print("repeated", m, len(request))
    if a.pair_clock:
        from trials.pairedtime import evaluate

        evaluate(t, m, a, service, fresh)
