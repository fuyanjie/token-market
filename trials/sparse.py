"""Expert-wise dense matmuls for native BF16 checkpoints. Keep model routing unchanged.
Modified linear kernels only. Verify against native layers on the device before use.
"""

import torch
import triton
import triton.language as tl


@triton.jit
def _linear(
    X,
    W,
    B,
    Y,
    order,
    off,
    blocks,
    K: tl.constexpr,
    N: tl.constexpr,
    E: tl.constexpr,
    FACTOR: tl.constexpr,
    TRANSPOSED: tl.constexpr,
    BIAS: tl.constexpr,
    BM: tl.constexpr,
    BN: tl.constexpr,
    BK: tl.constexpr,
):
    # 'order' holds sorted indices in the flattened [token,top_k] view.
    block = tl.program_id(0)
    if block >= tl.load(blocks + E):
        return
    expert = tl.sum((block >= tl.load(blocks + tl.arange(0, E) + 1)).to(tl.int32), axis=0)
    left = tl.load(off + expert)
    right = tl.load(off + expert + 1)
    rows = (block - tl.load(blocks + expert)) * BM + tl.arange(0, BM) + left
    col = tl.program_id(1) * BN + tl.arange(0, BN)
    good = rows < right
    pos = tl.load(order + rows, mask=good, other=0).to(tl.int32)
    src = pos // FACTOR
    a = tl.zeros((BM, BN), tl.float32)
    for k in range(0, K // BK):
        i = k * BK + tl.arange(0, BK)
        x = tl.load(X + src[:, None] * K + i[None, :], mask=good[:, None], other=0.0)
        if TRANSPOSED:
            w = tl.load(W + K * N * expert + i[:, None] * N + col[None, :])
        else:
            w = tl.load(W + K * N * expert + i[:, None] + col[None, :] * K)
        a += tl.dot(x, w)
    out = a.to(tl.bfloat16)
    if BIAS:
        out += tl.load(B + expert * N + col)[None, :]
    tl.store(Y + pos[:, None] * N + col[None, :], out, mask=good[:, None])


def group(layer, x, ids, weights, tuning=None):
    # Limit temporaries for long prefill, without dropping tokens or experts.
    if len(x) > 2048:
        return torch.cat(
            [
                group(layer, x[i : i + 2048], ids[i : i + 2048], weights[i : i + 2048])
                for i in range(0, len(x), 2048)
            ]
        )
    x = x.contiguous()
    m, h = x.shape
    e = layer.num_experts
    assert (
        ids.shape[0] == m and ids.shape == weights.shape and x.dtype == torch.bfloat16 and e in (32, 64)
    )
    k = ids.shape[-1]
    g = layer.gate_up_proj
    d = layer.down_proj
    transposed = hasattr(layer, "gate_up_proj_bias")
    bm = 16 if m * k < e * 24 else 64
    flat = ids.reshape(-1).long()
    cnt = torch.zeros((e + 1,), device=x.device, dtype=torch.int32)
    cnt.scatter_add_(0, flat + 1, torch.ones_like(flat, dtype=torch.int32))
    offsets = cnt.cumsum(0, dtype=torch.int32)
    blocks = ((cnt + bm - 1) // bm).cumsum(0, dtype=torch.int32)
    order = torch.argsort(flat).int()

    def project(x, w, b, factor):
        n1, n2 = w.shape[1:]
        nk, n = (n1, n2) if transposed else (n2, n1)
        assert (
            w.is_contiguous()
            and nk == x.shape[-1]
            and nk % 32 == 0
            and n % 64 == 0
            and w.dtype == x.dtype
        )
        bn = 64 if n % 128 or bm > 16 else 128
        bk, warps, stages = 32, 4, 1
        if tuning:
            limit, bk, warps, stages = tuning
            bn = min(bn, limit)
            assert nk % bk == 0
        out = x.new_empty(m * k, n)
        _linear[(min(m * k, (m * k) // bm + e), n // bn)](
            x,
            w,
            b if b is not None else x,
            out,
            order,
            offsets,
            blocks,
            nk,
            n,
            e,
            factor,
            transposed,
            b is not None,
            bm,
            bn,
            bk,
            num_warps=warps,
            num_stages=stages,
        )
        return out

    z = project(x, g, getattr(layer, "gate_up_proj_bias", None), k)
    if transposed:
        state = layer._apply_gate(z)
    else:
        a, v = z.chunk(2, dim=-1)
        state = layer.act_fn(a) * v
    y = project(state.contiguous(), d, getattr(layer, "down_proj_bias", None), 1)
    from trials.experts import reduce

    return reduce(y.view(m, k, h), weights, ids)


def install(model, m):
    from types import MethodType
    from trials.experts import dispatch

    target = [
        obj
        for obj in model.modules()
        if isinstance(getattr(obj, "gate_up_proj", None), torch.Tensor)
        and obj.gate_up_proj.ndim == 3
        and hasattr(obj, "down_proj")
    ]
    assert len(target) == {"ds": 26, "gl": 46, "os": 24}[m], len(target)

    def forward(
        self,
        hidden_states,
        top_k_index=None,
        top_k_weights=None,
        router_indices=None,
        routing_weights=None,
    ):
        if top_k_index is None:
            top_k_index, top_k_weights = router_indices, routing_weights
        return dispatch(self, hidden_states, top_k_index, top_k_weights)

    # Verify first and last against the unmodified reference layer. No labels or prompts.
    test = []
    with torch.inference_mode(), torch.random.fork_rng(devices=[0]):
        torch.manual_seed(4391)
        for layer in [target[0], target[-1]]:
            h = layer.down_proj.shape[-1] if m == "os" else layer.gate_up_proj.shape[-1]
            for n in (1, 13, 48, 320, 544):
                x = torch.randn(n, h, dtype=torch.bfloat16, device=layer.down_proj.device) * 0.4
                u = torch.randn(n, layer.num_experts, device=x.device).softmax(dim=-1)
                u, i = torch.topk(u, 6 if m == "ds" else 4)
                u = (u / u.sum(dim=-1, keepdim=True)).to(x.dtype)
                a = layer(x, i, u)
                b = dispatch(layer, x, i, u)
                test.append(float((a.float() - b.float()).norm() / a.float().norm().clamp_min(1e-12)))
        assert max(test) < 0.005, test
    for o in target:
        o.forward = MethodType(forward, o)
    print("expert check", len(target), test, flush=True)
