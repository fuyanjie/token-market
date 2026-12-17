"""Non-market Qwen3 generation control. Independent names, ledgers and destinations.

Fixed Qwen3-4B vs Qwen3.5-4B readers and Qwen3-8B vs Qwen3.5-9B terminal
services. Only real first deliveries can be used to generate second requests.
No grades or reference material here. Parallel tasks compare terminal pipelines.
"""

import os, sys, time
from pathlib import Path
from types import SimpleNamespace
from trials.paths import HOME, OPEN, records, save
from trials.jobs import collect, tasks, first
from trials.orders import follow
from trials.paper import pick, second
from trials.service import ids
from trials.backend import Service
from trials.serve import make_batches, save_record

VINTAGE = {"v4": "Qwen3-4B", "v8": "Qwen3-8B"}
MIDS = ("v4", "q4")
FINALS = ("v8", "q9")
SERIAL = {"mu", "wiki", "paper", "fin", "tat", "fan"}


def path(s, m):
    assert s in OPEN and m in ("v4", "v8", "q9")
    return Path("bank") / f"generation-{s}-{m}.jsonl"


def read(s, ms):
    b = collect(s, [m for m in ms if m.startswith("q")])
    for m in ms:
        if m == "q4":
            continue
        p = path(s, m)
        if p.exists():
            for u in records(p):
                k = (m, u["prompt"], 256)
                assert u["origin"] == "generation" and u["cap"] == 256 and u["model"] == m
                assert len(u["ids"]) == u["out"] <= 256 and k not in b
                b[k] = u
    return b


def requests(x):
    req = {r.role: r for r in first(x)}
    if x["kind"] in SERIAL:
        names = ("left", "right") if x["kind"] in ("wiki", "tat") else ("read",)
        return [req[k] for k in names], [req[k] for k in ("direct", "plan")]
    names = ["direct", "plan", "left", "right"]
    if x["kind"] == "tanq":
        names += ["attributesA", "attributesB"]
    return [], [req[k] for k in names]


def continuation(x, mid, b):
    req, _ = requests(x)
    first_rows = [b[mid, r.prompt, 256] for r in req]
    text = [u["output"] for u in first_rows]
    choice = None
    if x["kind"] == "paper":
        choice = pick(x, text[0])
        terminal = second(x, choice) if choice else None
    else:
        successors = follow(x, text)
        terminal = successors[0] if successors else None
        if terminal:
            assert terminal.role == ("bulk" if x["kind"] == "fan" else "solve")
    return first_rows, choice, terminal


def endpoint(m, a):
    if m == "q9":
        from trials.service import tokenizer

        t = tokenizer(m)
        return t, Service(m, t, a)
    from transformers import AutoTokenizer, AutoModelForCausalLM
    import torch
    from transformers.models.qwen3 import modeling_qwen3 as module

    assert os.environ["HIP_VISIBLE_DEVICES"].isdigit() and torch.cuda.device_count() == 1
    torch.set_num_threads(2)
    source = HOME / "models" / "qwen" / VINTAGE[m]
    t = AutoTokenizer.from_pretrained(
        source, local_files_only=True, trust_remote_code=False, padding_side="left"
    )
    assert t.pad_token_id is not None
    original = module.eager_attention_forward

    def chunk(mod, q, k, v, attention_mask, *args, **kw):
        if q.shape[2] <= 768 and q.shape[0] * q.shape[2] < 7000:
            return original(mod, q, k, v, attention_mask, *args, **kw)
        out = []
        for x in range(0, q.shape[2], 128):
            mask = (
                attention_mask[..., x : x + 128, :]
                if attention_mask is not None and attention_mask.shape[-2] > 1
                else attention_mask
            )
            h, _ = original(mod, q[..., x : x + 128, :], k, v, mask, *args, **kw)
            out.append(h)
        return torch.cat(out, dim=1), None

    module.eager_attention_forward = chunk
    print("loading", source.name)
    model = AutoModelForCausalLM.from_pretrained(
        source,
        dtype=torch.bfloat16,
        local_files_only=True,
        trust_remote_code=False,
        attn_implementation="eager",
        device_map={"": 0},
    ).eval()
    assert model.config.model_type == "qwen3"
    stops = model.generation_config.eos_token_id
    stop = set(stops if isinstance(stops, (tuple, list)) else [stops])
    stop.add(t.eos_token_id)
    service = object.__new__(Service)
    service.t = t
    service.device = torch.device("cuda:0")
    service.model = model
    service.stop = sorted(z for z in stop if z is not None)
    probe = ids(t, "Write only the answer to 2+3.")
    special = t.decode(probe)
    assert "<think>" in special and "</think>" in special
    save(
        "logs/" + m + "-vintage.json",
        dict(model=source.name, stop=service.stop, thinking=False, attention="eager", cap=256),
    )
    return t, service


def run(m, phases):
    import torch

    assert m in ("v4", "v8", "q9")
    assert set(phases.split("+")) <= {"first", "next"}
    assert (m != "v4" or phases == "first") and m != "q4"
    a = SimpleNamespace(
        model=m,
        batch=24,
        max_tokens=18200,
        stage="vintage_" + phases,
        attn="eager",
        experts="eager",
        fuse=False,
        mla=False,
    )
    start = time.monotonic()
    worker = None
    for stage in phases.split("+"):
        for s in OPEN:
            b = read(s, [m] if stage == "first" else [m, *MIDS])
            need = {}
            total = 0
            for j, x in enumerate(tasks(s)):
                if stage == "first":
                    now = requests(x)[int(m != "v4")]
                elif x["kind"] in SERIAL:
                    now = [continuation(x, mid, b)[-1] for mid in MIDS]
                else:
                    continue
                for r in now:
                    if r is None:
                        continue
                    total += 1
                    if (m, r.prompt, 256) not in b:
                        need.setdefault(r.prompt, dict(card=x["id"], prompt=r.prompt, role=r.role))
            if stage == "first":
                assert total == (192 if m == "v4" else 720)
            if need and worker is None:
                t, worker = endpoint(m, a)
            for row in need.values():
                row["ids"] = ids(t, row["prompt"])
                assert len(row["ids"]) + 256 <= 32768
            groups = list(make_batches(list(need.values()), a))
            pending = list(enumerate(groups))
            print("begin", m, s, stage, total, len(need), len(groups), flush=True)
            with path(s, m).open("a") as f:
                for ix, (num, group) in enumerate(pending):
                    try:
                        seqs, elapsed = worker.make([z["ids"] for z in group], 256)
                    except torch.cuda.OutOfMemoryError:
                        if len(group) == 1:
                            raise
                        torch.cuda.empty_cache()
                        half = len(group) // 2
                        pending.extend([(num, group[:half]), (num, group[half:])])
                        continue
                    for z, res in zip(group, seqs, strict=True):
                        save_record(
                            f, m, t, z, 256, res, "generation", len(group), elapsed, num, worker.stop, b
                        )
                    f.flush()
                    if ix % 4 == 0 or ix + 1 == len(pending):
                        print(
                            m,
                            s,
                            stage,
                            ix + 1,
                            len(pending),
                            len(group),
                            len(group[0]["ids"]),
                            round(elapsed, 1),
                            round(time.monotonic() - start, 1),
                            flush=True,
                        )
            check = read(s, [m])
            assert all((m, p, 256) in check for p in need)
            print("vintage_complete", m, s, stage, len(need), flush=True)


if __name__ == "__main__":
    run(*sys.argv[1:])
