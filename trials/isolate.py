"""MuSiQue 2x2 post-order intervention. No references or labels are imported.

One fixed delivery produces two paid options at the second step: use the
received note to re-rank the remaining pool and/or show it to the solver.
Both paths, including a blanked note, incur the same first bill. These calls
never enter the competition menu or the first-order replay bank.
"""

from pathlib import Path
from trials.jobs import tasks, collect
from trials.orders import initial, follow, report, bm25, lines, CLOSE
from trials.paths import OPEN, records
from market82.catalog import READ, CONTEXT

END = ("q4", "ge", "q9")
BILLS = ("zero", "rerank", "show", "both")


def variants(x, note):
    assert x["kind"] == "mu"
    xdocs = x["docs"]
    q = x["q"]
    note = report(note)
    seen = set(bm25(xdocs, q, 4))
    pool = [d for i, d in enumerate(xdocs) if i not in seen]
    default = set(bm25(pool, q, 4))
    prompted = set(bm25(pool, q + " " + note, 4))
    out = {}
    for show in range(2):
        for rerank in range(2):
            subset = prompted if rerank else default
            material = (
                "Search note: "
                + (note if show else "")
                + "\nAdditional passages:\n"
                + lines([pool[i] for i in sorted(subset)])
            )
            prompt = (
                CLOSE
                + " Give only the shortest correct answer.\n\n"
                + material
                + "\n\nQuestion: "
                + q
                + "\nAnswer:"
            )
            out[BILLS[2 * show + rerank]] = prompt
    assert out["both"] == follow(x, [note])[0].prompt
    assert out["zero"] == follow(x, [""])[0].prompt
    n = len(prompted - default)
    if not n:
        assert out["show"] == out["both"] and out["zero"] == out["rerank"]
    return out, n


def plans(s, bank):
    for i, x in enumerate(tasks(s)):
        if x["kind"] != "mu":
            continue
        a, b, c = initial(x)
        assert c.role == "read" and a.role == "direct"
        for reader in READ:
            paid = bank[reader, c.prompt, 256]
            variants1, n = variants(x, paid["output"])
            yield i, x, reader, paid, dict(direct=a.prompt, plan=b.prompt, **variants1), n


def filename(s, m):
    assert s in OPEN and m in END
    return Path("bank") / f"isolate-{s}-{m}.jsonl"


def lookup(s, ms):
    base = collect(s, set(READ) | set(ms))
    extra = {}
    for m in ms:
        p = filename(s, m)
        if not p.exists():
            continue
        for z in records(p):
            k = m, z["prompt"], 256
            assert z["model"] == m and z["origin"] == "ablation" and z["cap"] == 256
            assert k not in base and k not in extra
            extra[k] = z
    return base, extra


def execute(t, m, a, batcher, writer):
    from trials.service import ids
    from trials.backend import Service

    worker = None
    assert m in END
    for s in a.splits:
        base, extra = lookup(s, [m])
        cache = base | extra
        need = {}
        shared = set()
        for i, x, r, paid, c, n in plans(s, base):
            for role in ("direct", "plan", "both"):
                assert (m, c[role], 256) in base, (m, s, r, role)
            for role in BILLS:
                p = c[role]
                if (m, p, 256) in cache:
                    shared.add(p)
                    continue
                if p not in need:
                    token = ids(t, p)
                    assert len(token) + 256 <= CONTEXT[m]
                    need[p] = dict(prompt=p, card=x["id"], role=role, ids=token)
        if need and worker is None:
            worker = Service(m, t, a)
        groups = list(batcher(list(need.values()), a))
        print("interventions", m, s, len(groups), len(need), len(shared), flush=True)
        with filename(s, m).open("a") as f:
            for i, g in enumerate(groups):
                outputs, wall = worker.make([v["ids"] for v in g], 256)
                for p, tokens in zip(g, outputs, strict=True):
                    writer(f, m, t, p, 256, tokens, "ablation", len(g), wall, i, worker.stop, cache)
                f.flush()
        base, extra = lookup(s, [m])
        assert len(need) + len(shared) == len(set(u[4][key] for u in plans(s, base) for key in BILLS))
        assert len([(u[0], u[2]) for u in plans(s, base)]) == 72
        assert all((m, u[4][key], 256) in cache for u in plans(s, base) for key in BILLS)
        print(
            "verified_interventions", m, s, len(extra), sum(v["out"] for v in extra.values()), flush=True
        )
