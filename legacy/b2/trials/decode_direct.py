"""Server only. Strip Harmony messages before local evaluator. Preserve token counts.
This produces a temporary, private reference-free table, not included in the SDK.
"""

import json, math, sys
from market82.technology import typical
from trials.jobs import jobs, collect
from trials.paths import PRIVATE
from trials.service import visible, tokenizer
from trials.expanded import load_long


def rows(s, m, t):
    cache = collect(s, [m])
    newer = load_long(m, s)
    ref = {r["card"]: r["prompt"] for r in jobs(s, ["first"], "q9") if r["role"] == "direct"}
    baseline = collect(s, ["q9"])
    p, q = typical(m)
    a, b = typical("q9")
    counters = {}
    for r in jobs(s, ["first"], m):
        if r["role"] != "direct":
            continue
        key = r["card"]
        assert key not in counters
        root = cache[m, r["prompt"], 256]
        x = root["inp"]
        same = True
        changed = root["out"] == 256
        if changed:
            base = newer[key]
            assert base["x"] == x
            seq = base["ids"]
            same = bool(base["prefix"])
        else:
            assert key not in newer
            seq = root["ids"]
        assert len(seq) <= 1024
        ceiling = a * baseline["q9", ref[key], 256]["inp"] + b * 256
        caps = dict(orig=256, t48=48, t128=128, t256=256, t512=512, t1024=1024)
        # The first 256 displayable tokens are an evaluation target, not an uncharged output.
        ans, n = visible(t, m, seq)
        caps["v256"] = min(1024, len(seq) - n + 256 if n else 1024)
        targets = dict(b650=650, b1000=1000, b_ref=ceiling)
        for name, money in targets.items():
            caps[name] = max(0, min(1024, math.floor((money - x * p + 1e-7) / q)))
        for version, cap in caps.items():
            budget = targets.get(version, 0.0)
            ok = bool(cap > 0)
            source = root["ids"] if version == "orig" else seq
            z = source[:cap]
            response, seen = visible(t, m, z)
            if version == "orig" or (version == "t256" and same):
                assert response == root["output"] and seen == root["visible"], (m, key)
            if version == "v256":
                assert seen <= 256
            paid = x * p + q * len(z) if ok else 0
            if budget:
                assert paid <= budget + 1e-6
            yield dict(
                card=key,
                model=m,
                arm=version,
                raw=response if ok else "",
                input=x,
                output=len(z),
                seen=seen,
                match=int(same),
                new=int(changed),
                charge=paid,
                budget=budget,
                feasible=int(ok),
                cap=cap,
                empty=int(ok and not response.strip()),
                no_final=int(ok and not seen),
                hit=int(ok and len(z) == cap),
                unseen=len(z) - seen,
            )
        counters[key] = changed
    assert len(counters) == 240 and len(newer) == sum(counters.values())


if __name__ == "__main__":
    for m in sys.argv[1:]:
        t = tokenizer(m)
        for s in ("develop", "confirm"):
            path = PRIVATE / f"direct_{m}_{s}.jsonl"
            with path.with_suffix(".staging").open("w") as f:
                for i, r in enumerate(rows(s, m, t)):
                    print(json.dumps(r, separators=(",", ":")), file=f)
            path.with_suffix(".staging").replace(path)
            print(s, m, i + 1, flush=True)
