"""Meter shortened production at matched native, single-request replay. No answers in output.
Reuse the 40 replay control completions and time only the missing shortened executions.
"""

import time, os, json
from trials.backend import Service
from trials.jobs import collect, tasks
from trials.rebatch import selected
from trials.service import ids, visible
from trials.paths import PRIVATE, records, table


def evaluate(t, m, a, service=None, fresh=None):
    assert a.splits == ["develop"]
    fresh = fresh or {}
    req = selected(m)
    prior = {z["card"]: z for z in records(PRIVATE / f"one_{m}.jsonl")}
    assert len(prior) == len(req) == 40
    cache = collect("develop", [m])
    idx = {x["id"]: j for j, x in enumerate(tasks("develop"))}
    assert len(idx) == 240
    start = time.monotonic()
    name = PRIVATE / f"caps_{m}.jsonl"
    if name.exists():
        rec = list(records(name))
    else:
        rec = []
    seen = {(r["task"], r["cap"]) for r in rec}
    assert len(rec) == len(seen)
    with name.open("a") as target:
        for j, r in enumerate(req):
            k = r["card"]
            v = prior[k]
            inp = ids(t, r["prompt"])
            base = cache[m, r["prompt"], 256]
            assert len(inp) == base["inp"] and base["out"] == v["tokens"]
            for cap in (48, 128) if j % 2 else (128, 48):
                if (idx[k], cap) in seen:
                    continue
                n = v["replay"]
                measured = int(n >= cap)
                ref = fresh.get(k, base["ids"] if v["match"] else None)
                if measured:
                    if service is None:
                        service = Service(m, t, a)
                        service.make([ids(t, "Write only the answer to 2+3.")], 16)
                    tok, dt = service.make([inp], cap)
                    sent = next((i for i, z in enumerate(tok[0]) if z in service.stop), len(tok[0]))
                    answer, shown = visible(t, m, tok[0][:sent])
                    aligned = -1 if ref is None else int(tok[0][:sent] == ref[:cap])
                    s = int(v["one"].startswith(answer))
                else:
                    sent, shown, dt = n, v["seen"], v["seconds"]
                    aligned = s = 1
                row = dict(
                    model=m,
                    kind=k.split(".")[1],
                    task=idx[k],
                    cap=cap,
                    inp=len(inp),
                    native=n,
                    visible=v["seen"],
                    short=sent,
                    returned=shown,
                    reused=1 - measured,
                    aligned=aligned,
                    text_prefix=s,
                    measured=measured,
                    duration=v["seconds"],
                    alternate=dt,
                    delta=v["seconds"] - dt,
                    same_session=int(k in fresh),
                    card_index=int(os.environ["HIP_VISIBLE_DEVICES"]),
                )
                print(json.dumps(row), file=target, flush=True)
                rec.append(row)
                if measured:
                    print(
                        "short",
                        j,
                        cap,
                        n,
                        sent,
                        round(dt, 2),
                        round(time.monotonic() - start, 1),
                        flush=True,
                    )
    assert len(rec) == 80 and len(set((r["task"], r["cap"]) for r in rec)) == 80
    table(f"measured_caps_{m}", sorted(rec, key=lambda x: (x["task"], x["cap"])))
    print(
        "metered",
        m,
        sum(r["measured"] for r in rec),
        "new",
        "reused",
        sum(r["reused"] for r in rec),
        flush=True,
    )
