"""Reference accelerated inference for unquantized BF16 experts. Uses only native PyTorch kernels."""

import torch
from trials.sparse import group


def activate(layer, z):
    if hasattr(layer, "gate_up_proj_bias"):
        return layer._apply_gate(z)
    a, v = z.chunk(2, dim=-1)
    return layer.act_fn(a) * v


def reduce(y, w, ids):
    # Reference nn.Module walks experts in ascending ID order. Preserve its
    # intermediate BF16 rounding instead of reducing the branches in FP32.
    branch = (y * w[..., None]).to(y.dtype)
    ch = branch.gather(1, ids.argsort(1).unsqueeze(-1).expand_as(branch))
    out = ch[:, 0]
    for j in range(1, ch.shape[1]):
        out = out + ch[:, j]
    return out.contiguous()


def small(layer, x, i, w):
    """Evaluate a rectangular tile over the experts, then gather only the routed positions."""
    g = layer.gate_up_proj
    d = layer.down_proj
    os = hasattr(layer, "gate_up_proj_bias")
    a = torch.bmm(x.expand(len(g), -1, -1), g if os else g.transpose(1, 2))
    if os:
        a.add_(layer.gate_up_proj_bias[:, None])
    b = torch.bmm(activate(layer, a), d if os else d.transpose(1, 2))
    if os:
        b.add_(layer.down_proj_bias[:, None])
    return reduce(b[i, torch.arange(len(x), device=x.device)[:, None]], w, i)


def large(layer, x, i, w):
    """Contiguous inputs per expert and individual unpadded matmuls, for prefill."""
    k = i.shape[1]
    idx = i.reshape(-1).long()
    E = layer.num_experts
    n = torch.zeros(E, dtype=torch.int32, device=x.device)
    n.scatter_add_(0, idx, torch.ones_like(idx, dtype=torch.int32))
    order = idx.argsort()
    tokens = x[order // k]
    out = torch.empty_like(tokens)
    os = hasattr(layer, "gate_up_proj_bias")
    g = layer.gate_up_proj if os else layer.gate_up_proj.transpose(1, 2)
    d = layer.down_proj if os else layer.down_proj.transpose(1, 2)
    start = 0
    for e, m in enumerate(n.tolist()):
        if m:
            z = tokens[start : start + m] @ g[e]
            if os:
                z.add_(layer.gate_up_proj_bias[e])
            y = activate(layer, z) @ d[e]
            if os:
                y.add_(layer.down_proj_bias[e])
            out[start : start + m] = y
            start += m
    y = torch.empty_like(out)
    y[order] = out
    return reduce(y.view(len(x), k, -1), w, i)


def packed(layer, x, i, w):
    """Place each routed token in its own row in an expert pack. No overflow, eviction or rank truncation."""
    n, h = x.shape
    ne = layer.num_experts
    k = i.shape[1]
    ids = i.reshape(-1).long()
    counts = torch.zeros(ne, dtype=torch.int32, device=x.device)
    counts.scatter_add_(0, ids, torch.ones_like(ids, dtype=torch.int32))
    width = int(counts.max())
    # If one expert gets most of a long prefill, avoid needless padding.
    if width > 192 and n > 256:
        return large(layer, x, i, w)
    order = ids.argsort()
    pos = torch.arange(len(ids), device=x.device) - (counts.cumsum(0) - counts)[ids[order]]
    offset = ids[order] * width + pos
    dense = x.new_zeros(ne * width, h)
    dense[offset] = x[order // k]
    dense = dense.view(ne, width, h)
    g, d = layer.gate_up_proj, layer.down_proj
    os = hasattr(layer, "gate_up_proj_bias")
    a = torch.bmm(dense, g if os else g.transpose(1, 2))
    if os:
        a.add_(layer.gate_up_proj_bias[:, None])
    b = torch.bmm(activate(layer, a), d if os else d.transpose(1, 2))
    if os:
        b.add_(layer.down_proj_bias[:, None])
    pos = torch.empty_like(offset)
    pos[order] = offset
    y = b.view(ne * width, h)[pos].view(n, k, h)
    return reduce(y, w, i)


def dispatch(layer, x, i, w):
    if len(x) > 4096:
        return torch.cat(
            [large(layer, xx, ii, ww) for xx, ii, ww in zip(x.split(4096), i.split(4096), w.split(4096))]
        )
    os = hasattr(layer, "gate_up_proj_bias")
    n = len(x)
    if os and 8 <= n < 32:
        return small(layer, x, i, w)
    if (32 if os else 4) <= n <= (512 if os else 128):
        return packed(layer, x, i, w)
    if n >= 129:
        return large(layer, x, i, w)
    return group(layer, x, i, w, (128, 64, 4, 2))
