"""Prefix-reuse microbenchmark. No text or labels leave the host.
Compare exactly the second request after two ways of constructing its initial token state.
"""

from collections import defaultdict
from time import perf_counter
from statistics import median
import math
from trials.jobs import jobs
from trials.service import ids
from trials.paths import table


def benchmark(service, m, t):
    import torch

    rows = defaultdict(dict)
    for r in jobs("develop", ["first"], m):
        k = r["card"].split(".")[1]
        if k not in ("bundle", "tanq", "paper", "mu", "tat", "fin", "wiki") or r["role"] not in (
            "left",
            "right",
            "direct",
            "plan",
            "fix1",
            "fix2",
            "attributesA",
            "attributesB",
        ):
            continue
        rows[r["card"]][r["role"]] = ids(t, r["prompt"])
    pairs = [("direct", "plan"), ("left", "right"), ("fix1", "fix2"), ("attributesA", "attributesB")]
    test = []
    for k, g in sorted(rows.items()):
        if not k.endswith((".00", ".05", ".10", ".15", ".20", ".23")):
            continue
        for p, q in pairs:
            if p not in g or q not in g:
                continue
            c0 = 0
            for a, b in zip(g[p], g[q]):
                if a != b:
                    break
                c0 += 1
            c = min(c0, len(g[q]) - 1) // 16 * 16
            test.append((k.split(".")[1], k.split(".")[-1], p, q, c, len(g[p]), g[q]))

    dev = service.device

    def run(seq, past=None, start=0):
        x = torch.tensor([seq[start:]], device=dev)
        mask = torch.ones((1, len(seq)), dtype=torch.long, device=dev)
        torch.cuda.synchronize()
        begin = perf_counter()
        z = service.model(
            input_ids=x, attention_mask=mask, past_key_values=past, use_cache=True, logits_to_keep=1
        )
        torch.cuda.synchronize()
        elapsed = perf_counter() - begin
        return z.past_key_values, z.logits[0, -1, :].float().clone(), elapsed

    obs = []
    with torch.inference_mode():
        run(ids(t, "What is 2 + 2?"))
        for i, (kind, idx, source, role, c, source_n, seq) in enumerate(test):
            info = dict(
                model=m,
                kind=kind,
                idx=idx,
                pair=source + "/" + role,
                first=source_n,
                second=len(seq),
                common_16=c,
            )
            # A 128 token lower threshold is a scenario, not a provider guarantee.
            if c < 128:
                obs.append(dict(**info, measured=0, full=0, warm=0, build=0, error=0, top=0))
                continue
            delta = []
            for j in range(3):

                def warm():
                    p, _, d = run(seq[:c])
                    v, x, t = run(seq, p, c)
                    assert v.get_seq_length() == len(seq)
                    return x, t, d

                def fresh():
                    v, x, t = run(seq)
                    assert v.get_seq_length() == len(seq)
                    return x, t

                if (i + j) % 2 == 0:
                    a, a1, a2 = warm()
                    b, b1 = fresh()
                else:
                    b, b1 = fresh()
                    a, a1, a2 = warm()
                use = torch.isfinite(a) & torch.isfinite(b)
                assert torch.equal(torch.isfinite(a), torch.isfinite(b)) and use.sum() > 0
                delta.append(
                    (
                        b1,
                        a1,
                        a2,
                        float((b[use] - a[use]).norm() / b[use].norm().clamp_min(1.0e-8)),
                        int(b.argmax() == a.argmax()),
                    )
                )
            assert all(math.isfinite(x) for r in delta for x in r)
            z = list(map(median, zip(*delta)))
            obs.append(dict(**info, measured=1, full=z[0], warm=z[1], build=z[2], error=z[3], top=z[4]))
            print(m, len(obs), kind, idx, role, c, len(seq), [round(a, 4) for a in z], flush=True)
    table("warm_" + m, obs)
    print("cache", m, len(obs), sum(a["measured"] for a in obs), sum(a["top"] for a in obs))
