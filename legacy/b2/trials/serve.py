"""Run on exactly one previously checked accelerator. Only train, develop and analyzed confirm."""

from collections import Counter, defaultdict
import argparse, time, json, hashlib, random
from market82.catalog import MODEL, CONTEXT
from trials.jobs import jobs, collect, ledger
from trials.paths import OPEN, table
from trials.service import tokenizer, ids, visible
from trials.backend import Service


def clock(backend, m, t, a):
    import torch

    # Pre-specified development documents, no labels. Boundary times include dispatch overhead.
    queries = defaultdict(list)
    for job in jobs("develop", ["first"], m):
        if job["role"] != "direct":
            continue
        k = job["card"].split(".")[1]
        queries[k].append(ids(t, job["prompt"]))
    assert len(queries) == 10 and all(len(g) == 24 for g in queries.values())
    warm = ids(t, "Write only the answer to 2+3.")
    first, dt = backend.make([warm], 48)
    text, seen = visible(t, m, [z for z in first[0] if z not in backend.stop])
    print("warm", len(first[0]), seen, "end", first[0][-1] in backend.stop, "seconds", round(dt, 3))
    cases = [
        (k, i, b, c)
        for k in sorted(queries)
        for i, b, lengths in [(0, 1, (1, 16, 64)), (8, 1, (1, 16, 64)), (16, 1, (32,)), (20, 4, (16, 64))]
        for c in lengths
    ]
    if a.stage == "longclock":
        cases = [
            (k, 13, 1, 128 if k not in ("bundle", "paper", "live", "tanq") else 256)
            for k in sorted(queries)
        ]
    random.Random(701).shuffle(cases)
    rows = []
    for kind, i, b, cap in cases:
        seqs = queries[kind][i : i + b]
        if a.max_tokens < max(map(len, seqs)) * b and b > 1:
            print("calibration omitted batched", kind, b, cap, "capacity")
            continue
        torch.cuda.reset_peak_memory_stats()
        _, sec = backend.make(seqs, cap, True)
        r = dict(
            model=m,
            kind=kind,
            doc=i,
            fold=("tail" if i == 13 else "single" if i in [0, 8] else "batch" if b > 1 else "test"),
            batch=b,
            inp=sum(map(len, seqs)),
            width=max(map(len, seqs)),
            out=cap,
            seconds=sec,
            peak_GiB=round(torch.cuda.max_memory_allocated() / 2**30, 4),
            attn=a.attn,
        )
        rows.append(r)
        print("time", m, len(rows), kind, i, b, r["width"], cap, round(sec, 4), r["peak_GiB"])
        table(a.stage + "_" + m, rows)
    assert sum(r["batch"] == 1 for r in rows) == (10 if a.stage == "longclock" else 70)
    print("calibrated", m, len(rows))


def make_batches(group, a):
    group.sort(key=lambda j: (-len(j["ids"]), j["card"], j["role"]))
    i = 0
    while i < len(group):
        n = min(a.batch, max(1, a.max_tokens // len(group[i]["ids"])))
        yield group[i : i + n]
        i += n


def save_record(f, m, t, row, cap, tokens, source, batch, sec, i, stop, cache):
    end = next((h for h, z in enumerate(tokens) if z in stop), len(tokens))
    eos = None if end == len(tokens) else tokens[end]
    actual = tokens[:end]
    out, n = visible(t, m, actual)
    key = m, row["prompt"], cap
    assert end <= cap and key not in cache
    assert n <= end
    x = dict(
        card=row["card"],
        role=row["role"],
        prompt=row["prompt"],
        model=m,
        cap=cap,
        out=end,
        inp=len(row["ids"]),
        ids=actual,
        eos=eos,
        output=out,
        visible=n,
        batch=batch,
        origin=source,
        batch_sec=sec,
        batch_no=i,
        kept=batch,
    )
    f.write(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n")
    cache[key] = x


def digest(p):
    return int(hashlib.sha256(p.encode()).hexdigest()[:16], 16)


def followup(m, t, a, service):
    """Optional measurement blocks reuse only the loaded weights, not any generation cache."""
    import torch
    from copy import copy
    from trials.paths import TABLES

    assert m in ("ds", "gl", "os") and a.part == "0/1" and not a.local
    assert a.stage in ("past", "first+next", "check") and a.fuse
    assert a.mla == (m != "os")
    if service is None:
        service = Service(m, t, a)
    other = copy(a)
    other.after = None
    other.splits = ["develop"]
    other.verify = 0
    torch.cuda.synchronize()
    torch.cuda.empty_cache()
    print("followup", m, a.after, flush=True)
    if a.after == "timing":
        from trials.warm_cache import benchmark

        assert not any((TABLES / f"{stage}_{m}.csv").exists() for stage in ("longclock", "warm"))
        other.stage = "longclock"
        clock(service, m, t, other)
        other.stage = "cachetime"
        benchmark(service, m, t)
        # The historical matched examples are generated after all time measurements.
        if a.stage != "past":
            other.stage = "past"
            other.splits = ["past"]
            other.batch = min(a.batch, 64)
            other.by_length = False
            main(other, service)
    else:
        assert a.after == "controls"
        from trials.watts import assess
        from trials.rebatch import sample

        other.stage = "watts"
        assess(service, m, t, other)
        other.stage = "rebatch"
        other.pair_clock = True
        sample(t, m, other, service)
    print("finished followup", m, a.after, flush=True)


def main(a, service=None):
    import torch

    m = a.model
    t = tokenizer(m) if service is None else service.t
    started = time.monotonic()
    if a.stage == "isolate":
        from trials.isolate import execute

        return execute(t, m, a, make_batches, save_record)
    if a.stage == "pairtime":
        from trials.pairedtime import evaluate

        return evaluate(t, m, a)
    if a.stage == "compare_ops":
        from trials.compare_ops import compare

        return compare(m, t, a)
    if a.stage == "rebatch":
        from trials.rebatch import sample

        return sample(t, m, a)
    if a.stage == "direct1024":
        from trials.expanded import expand

        return expand(t, m, a, make_batches)
    if a.stage == "watts":
        from trials.watts import assess

        return assess(Service(m, t, a), m, t, a)
    if a.stage == "cachetime":
        from trials.warm_cache import benchmark

        return benchmark(Service(m, t, a), m, t)
    if a.stage in ("clock", "longclock"):
        return clock(Service(m, t, a), m, t, a)
    shard, shards = map(int, a.part.split("/"))
    assert 0 <= shard < shards
    stats = Counter()
    repeat = []
    for s in a.splits:
        stage = a.stage.split("+")
        cache = collect(s, (m,), part=a.part)
        buckets = defaultdict(list)
        existing = 0
        call = jobs(s, stage, m)
        for r in call:
            p = r["prompt"]
            if digest(p) % shards != shard:
                continue
            if a.role != "any" and not any(r["role"].startswith(v) for v in a.role.split(",")):
                continue
            if a.kind != "any" and r["card"].split(".")[1] not in a.kind.split(","):
                continue
            if a.sample and not r["card"].endswith(".00"):
                continue
            if (m, p, 256) in cache:
                existing += 1
                root = cache[m, p, 256]
                assert root["out"] == len(root["ids"])
                missing = [b for b in r["caps"] if b < root["out"] and (m, p, b) not in cache]
                if not missing:
                    continue
                side = "cache"
            else:
                if a.local:
                    continue
                side = "new"
            r["ids"] = ids(t, p)
            if len(r["ids"]) + 256 > CONTEXT[m]:
                raise ValueError((s, m, r["card"], len(r["ids"]), "material exceeds common limit"))
            if side == "cache":
                assert len(r["ids"]) == root["inp"]
            # A fixed input-only packing strategy for large sparse checkpoints.
            # No completion lengths, provenance labels or answers influence batching.
            if a.by_length:
                buckets[side, "all", "all"].append(r)
            else:
                buckets[side, r["card"].split(".")[1], r["role"].rstrip("0123456789")].append(r)
        batches = [
            (key[0], group)
            for key, bucket in sorted(buckets.items())
            for group in make_batches(bucket, a)
        ]
        if not a.local and service is None and any(k == "new" for k, _ in batches):
            service = Service(m, t, a)
        print("pending", s, len(call), "matched", existing, "batches", len(batches))
        path = ledger(s, m, a.part)
        with path.open("a") as f:
            for i, (tag, batch) in enumerate(batches):
                seqs = [r["ids"] for r in batch]
                if tag == "new":
                    try:
                        new, sec = service.make(seqs, 256)
                    except torch.cuda.OutOfMemoryError:
                        if len(seqs) == 1:
                            raise
                        torch.cuda.empty_cache()
                        mid = len(seqs) // 2
                        batches.extend([(tag, batch[:mid]), (tag, batch[mid:])])
                        print("subdivide", s, m, len(seqs), flush=True)
                        continue
                    for r, y in zip(batch, new):
                        save_record(f, m, t, r, 256, y, "native", len(seqs), sec, i, service.stop, cache)
                        stats["native"] += 1
                    if (
                        a.verify
                        and s == "develop"
                        and (not repeat or (len(repeat) < a.verify and any(len(y) > 48 for y in new)))
                    ):
                        test = 48 if len(repeat) % 2 == 0 else 128
                        # Compare the actual greedy prefix at a second max_new_tokens in the identical batch.
                        check, verify_s = service.make(seqs, test)
                        same = all(x[:test] == y for x, y in zip(new, check))
                        repeat.append(
                            dict(
                                model=m,
                                batch=i,
                                limit=test,
                                n=len(new),
                                binding=sum(cache[m, r["prompt"], 256]["out"] > test for r in batch),
                                matching=int(same),
                                seconds=verify_s,
                            )
                        )
                        table(f"prefix_{m}_{a.stage}_{shard}", repeat)
                        if not same:
                            raise RuntimeError("prefix mismatch with matched batch")
                    print(
                        s,
                        m,
                        i + 1,
                        len(batches),
                        batch[0]["role"],
                        max(map(len, seqs)),
                        len(seqs),
                        len(new[0]),
                        round(sec, 2),
                        round(time.monotonic() - started, 1),
                        flush=True,
                    )
                for r in batch:
                    p = r["prompt"]
                    root = cache[m, p, 256]
                    for bound in r["caps"]:
                        if root["out"] > bound and (m, p, bound) not in cache:
                            save_record(
                                f, m, t, r, bound, root["ids"][:bound], "prefix", 0, 0, i, (), cache
                            )
                            stats["prefix"] += 1
                f.flush()
        print("complete", m, s, dict(stats), flush=True)
    if service:
        print("peak GiB", round(torch.cuda.max_memory_allocated() / 2**30, 3))
    if getattr(a, "after", None):
        followup(m, t, a, service)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", choices=MODEL)
    p.add_argument("stage")
    p.add_argument("splits", nargs="*")
    p.add_argument("--attn", default="eager")
    p.add_argument("--experts", default="eager")
    p.add_argument("--pair-clock", action="store_true")
    p.add_argument("--after", choices=["timing", "controls"])
    p.add_argument("--by-length", action="store_true")
    p.add_argument("--fuse", action="store_true")
    p.add_argument("--mla", action="store_true")
    p.add_argument("--sample", action="store_true")
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--verify", type=int, default=0)
    p.add_argument("--max-tokens", type=int, default=16000)
    p.add_argument(
        "--local",
        action="store_true",
        help="fill bound variants from matching generated tokens on server CPU",
    )
    p.add_argument("--part", default="0/1")
    p.add_argument("--role", default="any")
    p.add_argument("--kind", default="any")
    args = p.parse_args()
    args.splits = args.splits or ("develop", "train", "confirm")
    if args.stage == "past":
        args.splits = ("past",)
    else:
        assert set(args.splits) <= set(OPEN)
    main(args)
