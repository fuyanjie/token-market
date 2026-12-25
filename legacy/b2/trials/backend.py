"""Torch text inference only. Do not use hidden answer tokens in buyer-visible fields."""

from importlib import import_module
from pathlib import Path
import os, time, json
from market82.catalog import MODEL
from trials.service import directory
from trials.paths import save


def tile_attention(m):
    # Masked eager attention, evaluated on successive query rows to cap peak allocation.
    import torch

    part = (
        "qwen3_5"
        if m.startswith("q")
        else dict(
            m3="ministral3", ge="gemma3", ll="llama", ds="deepseek_v2", gl="glm4_moe_lite", os="gpt_oss"
        )[m]
    )
    impl = import_module("transformers.models." + part + ".modeling_" + part)
    original = impl.eager_attention_forward
    size = 128 if m.startswith("q") or m == "gl" else 256

    def forward(module, query, key, value, attention_mask, *args, **kwargs):
        length = query.shape[-2]
        if length <= size * 8 and length * query.shape[0] < 9000:
            return original(module, query, key, value, attention_mask, *args, **kwargs)
        out = []
        for i in range(0, length, size):
            mask = attention_mask
            if mask is not None and mask.shape[-2] != 1:
                mask = mask[..., i : i + size, :]
            y, weights = original(module, query[..., i : i + size, :], key, value, mask, *args, **kwargs)
            out.append(y)
            del weights
        return torch.cat(out, dim=1), None

    impl.eager_attention_forward = forward


class Service:
    def __init__(self, m, t, a):
        import torch, transformers
        from transformers import AutoModelForCausalLM
        from transformers.utils.quantization_config import Mxfp4Config, FineGrainedFP8Config

        self.m = m
        self.t = t
        assert os.environ["HIP_VISIBLE_DEVICES"].isdigit() and torch.cuda.device_count() == 1
        torch.set_num_threads(2)
        self.device = torch.device("cuda:0")
        if not m.startswith("q"):
            assert Path(f"logs/{m}-digests.json").is_file()
        options = dict(
            dtype=torch.bfloat16,
            local_files_only=True,
            trust_remote_code=False,
            attn_implementation=a.attn,
            device_map={"": 0},
        )
        if a.attn == "eager":
            tile_attention(m)
        if m == "m3":
            options["quantization_config"] = FineGrainedFP8Config(dequantize=True)
        if m == "os":
            options["quantization_config"] = Mxfp4Config(dequantize=True)
        if m in ("ds", "gl", "os"):
            options["experts_implementation"] = a.experts
        print("loading", m, a.attn, flush=True)
        cfg = transformers.AutoConfig.from_pretrained(
            directory(m), local_files_only=True, trust_remote_code=False
        )
        factory = AutoModelForCausalLM
        if m in ("ge", "m3"):
            factory = getattr(transformers, cfg.architectures[0])
        start = time.monotonic()
        self.model = factory.from_pretrained(directory(m), **options).eval()
        if m in ("ds", "gl", "os") and a.experts == "eager" and a.fuse:
            from trials.sparse import install

            install(self.model, m)
        if a.mla:
            assert m in ("ds", "gl") and a.attn == "eager"
            from trials.latent import install as absorb

            absorb(self.model)
        stop = self.model.generation_config.eos_token_id
        stop = set(stop if isinstance(stop, (list, tuple)) else [stop])
        stop.add(t.eos_token_id)
        self.stop = sorted(x for x in stop if x is not None)
        self.meta = dict(
            model=MODEL[m],
            architecture=type(self.model).__name__,
            transformers=transformers.__version__,
            torch=torch.__version__,
            device=torch.cuda.get_device_name(0),
            dtype="bfloat16",
            stop=self.stop,
            tokenizer=type(t).__name__,
            pad=t.pad_token_id,
            greedy=True,
            attention=a.attn,
            experts=a.experts,
            fused=a.fuse,
            latent=a.mla,
            thinking="low" if m == "os" else "disabled if supported",
            native_tokenizer=True,
            frozen="2026-12-17",
            load_seconds=round(time.monotonic() - start, 3),
            GB=round(torch.cuda.memory_allocated() / 1e9, 3),
        )
        save(f"logs/{m}-{os.environ['HIP_VISIBLE_DEVICES']}-{a.stage}.json", self.meta)
        print("loaded", json.dumps(self.meta), flush=True)

    def make(self, seqs, cap, force=False):
        import torch

        width = max(map(len, seqs))
        batch = len(seqs)
        with torch.inference_mode():
            x = torch.tensor(
                [[self.t.pad_token_id] * (width - len(z)) + z for z in seqs],
                dtype=torch.long,
                device=self.device,
            )
            mask = torch.tensor(
                [[0] * (width - len(z)) + [1] * len(z) for z in seqs],
                dtype=torch.long,
                device=self.device,
            )
            torch.cuda.synchronize()
            start = time.perf_counter()
            gen = self.model.generate(
                input_ids=x,
                attention_mask=mask,
                do_sample=False,
                temperature=None,
                top_p=None,
                top_k=None,
                pad_token_id=self.t.pad_token_id,
                eos_token_id=self.stop,
                max_new_tokens=cap,
                min_new_tokens=cap if force else 0,
                use_cache=True,
            )
            torch.cuda.synchronize()
            duration = time.perf_counter() - start
            new = gen[:, width:].tolist()
            assert len(new) == batch
            if force:
                assert len(new[0]) == cap
            return new, duration
