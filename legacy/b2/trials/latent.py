"""Decode-only MLA weight absorption with a latent cache. No reduced rank, eviction or new approximation.
Compare the two algebraically equivalent paths in BF16 on hardware; rounding can change a generated token.
"""

from types import MethodType
import torch


def attention(self, hidden_states, position_embeddings, attention_mask, past_key_values=None, **kwargs):
    # The compressed and positional channels are cached before splitting the latent into heads.
    b, t, _ = hidden_states.shape
    H = self.num_heads
    d = self.qk_nope_head_dim
    dr = self.qk_rope_head_dim
    dv = self.v_head_dim
    r = self.config.kv_lora_rank
    if self.q_lora_rank is None:
        q = self.q_proj(hidden_states)
    else:
        q = self.q_b_proj(self.q_a_layernorm(self.q_a_proj(hidden_states)))
    q = q.view(b, t, H, d + dr).transpose(1, 2)
    q_un, q_rot = q.split((d, dr), dim=-1)
    z = self.kv_a_proj_with_mqa(hidden_states)
    lat, k_rot = z.split([r, dr], dim=-1)
    lat = self.kv_a_layernorm(lat).unsqueeze(1)
    k_rot = k_rot.unsqueeze(1)
    if self.config.model_type == "deepseek_v2":
        from transformers.models.deepseek_v2.modeling_deepseek_v2 import apply_rotary_emb

        q_rot, k_rot = apply_rotary_emb(q_rot, k_rot, position_embeddings.to(q_rot.device))
    else:
        from transformers.models.glm4_moe_lite.modeling_glm4_moe_lite import (
            apply_rotary_pos_emb,
            apply_rotary_pos_emb_interleave,
        )

        rotate = apply_rotary_pos_emb_interleave if self.config.rope_interleave else apply_rotary_pos_emb
        q_rot, k_rot = rotate(q_rot, k_rot, *position_embeddings)
    if past_key_values is not None:
        lat, k_rot = past_key_values.update(lat, k_rot, self.layer_idx)
    m = lat.shape[2]
    mask = attention_mask
    if mask is not None:
        mask = mask[..., :m]
    if t == 1:
        # W_k: H x d x r. W_v: H x dv x r. No H-fold copy of a long sequence.
        u = self.kv_b_proj.weight.view(H, d + dv, r)
        w_k, w_v = u.split([d, dv], dim=1)
        ql = torch.bmm(q_un.squeeze(2).transpose(0, 1), w_k).transpose(0, 1)
        a = torch.bmm(ql, lat[:, 0].transpose(1, 2))
        a = a + torch.bmm(q_rot.squeeze(2), k_rot[:, 0].transpose(1, 2))
        a = a * self.scaling
        if mask is not None:
            a = a + mask.squeeze(-2)
        p = a.softmax(dim=-1, dtype=torch.float32).to(q.dtype)
        context = torch.bmm(p, lat[:, 0])
        result = torch.bmm(context.transpose(0, 1), w_v.transpose(1, 2)).transpose(0, 1).unsqueeze(1)
    else:
        # Prefill in the unabsorbed representation to avoid excess work on the query length.
        kv = self.kv_b_proj(lat[:, 0]).view(b, m, H, d + dv).transpose(1, 2)
        keys, values = kv.split([d, dv], dim=-1)
        keys = torch.cat([keys, k_rot.expand(-1, H, -1, -1)], dim=-1)
        queries = torch.cat([q_un, q_rot], dim=-1)
        parts = []
        block = max(16, min(512, (16 * 1024 * 1024) // (b * m * H)))
        for left in range(0, t, block):
            end = min(t, left + block)
            stop = m - t + end
            a = (queries[:, :, left:end] @ keys[:, :, :stop].transpose(2, 3)) * self.scaling
            if mask is not None:
                a = a + mask[..., left:end, :stop]
            else:
                past = m - t
                valid = (
                    torch.arange(stop, device=z.device)[None, :]
                    <= torch.arange(past + left, past + end, device=z.device)[:, None]
                )
                a = a.masked_fill(~valid, torch.finfo(a.dtype).min)
            p = a.softmax(dim=-1, dtype=torch.float32).to(q.dtype)
            parts.append(p @ values[:, :, :stop])
        result = torch.cat(parts, dim=2).transpose(1, 2)
    return self.o_proj(result.reshape(b, t, -1).contiguous()), None


def install(model):
    modules = [m for m in model.modules() if hasattr(m, "kv_b_proj") and hasattr(m, "kv_a_proj_with_mqa")]
    assert len(modules) == model.config.num_hidden_layers
    for m in modules:
        assert m.kv_b_proj.bias is None
        m.forward = MethodType(attention, m)
    print("MLA activated", len(modules))
