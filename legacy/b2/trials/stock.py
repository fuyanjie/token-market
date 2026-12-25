"""Development-only complete-answer reference using the checkpoint's standard eager operators.

No reading of responses, scores or market decisions. The three accelerated deployments use
the same input selection as trials.rebatch. Only display text and counts enter PRIVATE.
"""

from types import SimpleNamespace
import hashlib, json, os, sys, time
from trials.paths import PRIVATE, records
from trials.service import ids, tokenizer, visible
from trials.backend import Service
from trials.rebatch import selected


def key(seq):
    return hashlib.sha256(json.dumps(seq, separators=(",", ":")).encode()).hexdigest()


def run(m):
    assert m in ("ds", "gl", "os")
    a = SimpleNamespace(experts="eager", attn="eager", fuse=False, mla=False, stage="stock")
    t = tokenizer(m)
    request = selected(m)
    text = {r["card"]: key(r["prompt"]) for r in request}
    items = {r["card"]: ids(t, r["prompt"]) for r in request}
    assert len(items) == 40 and all(len(x) + 256 <= 32768 for x in items.values())
    out = PRIVATE / f"standard_{m}.jsonl"
    done = set()
    if out.exists():
        for z in records(out):
            c = z["card"]
            assert (
                c not in done
                and z["model"] == m
                and z["prompt_hash"] == key(items[c])
                and z["text_hash"] == text[c]
            )
            assert z["device"] == int(os.environ["HIP_VISIBLE_DEVICES"])
            done.add(c)
    service = None
    start = time.monotonic()
    with out.open("a") as w:
        for c, seq in items.items():
            if c in done:
                continue
            if service is None:
                service = Service(m, t, a)
                assert not service.meta["fused"] and not service.meta["latent"]
            y, sec = service.make([seq], 256)
            n = next((j for j, v in enumerate(y[0]) if v in service.stop), len(y[0]))
            answer, display = visible(t, m, y[0][:n])
            assert 0 <= display <= n <= 256
            raw = dict(
                model=m,
                card=c,
                inp=len(seq),
                prompt_hash=key(seq),
                text_hash=text[c],
                out=n,
                seen=display,
                answer=answer,
                seconds=sec,
                device=int(os.environ["HIP_VISIBLE_DEVICES"]),
            )
            print(json.dumps(raw, separators=(",", ":")), file=w, flush=True)
            done.add(c)
            print(
                "standard",
                m,
                len(done),
                len(seq),
                n,
                display,
                round(sec, 2),
                round(time.monotonic() - start, 1),
                flush=True,
            )
    assert len(done) == 40
    print("completed standard", m, len(done))


if __name__ == "__main__":
    assert len(sys.argv) == 2
    run(sys.argv[1])
