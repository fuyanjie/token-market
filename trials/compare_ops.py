"""Hold prefixes fixed and compare predictives, then compare actual native and optimized free runs.
Use only the development-side first material. Outputs and tokens never leave device memory / process.
"""

from types import SimpleNamespace
from trials.backend import Service
from trials.service import ids
from trials.jobs import jobs
from trials.paths import table
import torch


def compare(m, t, a):
    assert m in ("ds", "gl", "os") and a.fuse and a.mla == (m != "os") and a.attn == "eager"
    reference = Service(m, t, SimpleNamespace(**(vars(a) | dict(fuse=False, mla=False))))
    requests = {}
    for r in jobs("develop", ["first"], m):
        if r["role"] == "direct":
            k = r["card"].split(".")[1]
            requests.setdefault(k, []).append(ids(t, r["prompt"]))
    assert len(requests) == 10 and all(len(rows) == 24 for rows in requests.values())
    query = {k: min(v, key=len) for k, v in requests.items()}
    print("inputs", {k: len(z) for k, z in query.items()})
    h = 12

    def replay(inputs, draw=None):
        model = reference.model
        r = torch.tensor([inputs], device="cuda")
        logits = []
        cache = None
        gen = []
        for j in range(h):
            mask = torch.ones(1, len(inputs) + j, dtype=torch.long, device=r.device)
            batch = model(
                input_ids=r, attention_mask=mask, use_cache=True, past_key_values=cache, logits_to_keep=1
            )
            cache = batch.past_key_values
            z = batch.logits[0, -1, :].float()
            logits.append(z.cpu())
            token = int(z.argmax())
            gen.append(token)
            r = torch.tensor([[token if draw is None else draw[j]]], device="cuda")
            del batch
        return torch.stack(logits), gen

    with torch.inference_mode():
        targets = {k: replay(x) for k, x in sorted(query.items())}
        from trials.sparse import install

        install(reference.model, m)
        if a.mla:
            from trials.latent import install as lat

            lat(reference.model)
        out = []
        for k, (u, old) in targets.items():
            v, new = replay(query[k], old)
            # A padded vocabulary may be masked to -inf. Only exclude positions
            # that both executions assign zero probability at the same step.
            inactive = torch.isneginf(u) & torch.isneginf(v)
            assert torch.isfinite(u[~inactive]).all() and torch.isfinite(v[~inactive]).all()
            assert ((~inactive).sum(1) >= 2).all()
            masked = int(inactive.sum())
            common = next((i for i in range(h) if new[i] != old[i]), h)
            if common == h:
                n = h
            else:
                _, free = replay(query[k])
                assert free[:common] == old[:common] and free[common] != old[common]
                n = sum(x == y for x, y in zip(free, old))
            A = u.log_softmax(-1)
            B = v.log_softmax(-1)
            kl = (A.exp() * (A - B).masked_fill(inactive, 0)).sum(-1)
            assert torch.isfinite(kl).all()
            ref = u.topk(2, dim=1).values
            out.append(
                dict(
                    model=m,
                    kind=k,
                    input=len(query[k]),
                    steps=h,
                    equal=sum(int(x == y) for x, y in zip(old, new)),
                    first=int(old[0] == new[0]),
                    prefix=common,
                    freerun=n,
                    mean_kl=float(kl.mean()),
                    max_kl=float(kl.max()),
                    max_abs=float((u - v).masked_fill(inactive, 0).abs().amax()),
                    pad_masked=masked,
                    margin=float((ref[:, 0] - ref[:, 1]).mean()),
                )
            )
            print(k, out[-1]["equal"], common, round(out[-1]["mean_kl"], 5), flush=True)
        table(f"predictives_{m}", out)
        print("finished", m, len(out), sum(z["equal"] for z in out), h * len(out))
