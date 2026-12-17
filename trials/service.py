"""Text-only frozen chat interfaces and token accounting. Run on the inference host."""

import sys, time, re, json, traceback, hashlib
from pathlib import Path
from statistics import median
from market82.catalog import MODEL, CONTEXT
from trials.paths import HOME, save, table, OPEN
from trials.jobs import jobs


def directory(m):
    import os
    if os.environ.get("TM_LOCAL_MODELS"):
        return Path(os.environ["TM_LOCAL_MODELS"]) / m
    staged = Path("work/verified-public") / MODEL[m]
    if m in ("ds", "gl", "os") and (staged / "sha256-verified.json").is_file():
        return staged
    return (HOME / "models/qwen" if m.startswith("q") else Path("models")) / MODEL[m]


def tokenizer(m):
    from transformers import AutoTokenizer

    folder = directory(m)
    t = AutoTokenizer.from_pretrained(
        folder, padding_side="left", local_files_only=True, trust_remote_code=False
    )
    if not isinstance(t.chat_template, str) and m == "m3":
        from transformers import TokenizersBackend

        t = TokenizersBackend.from_pretrained(folder, padding_side="left", local_files_only=True)
    assert isinstance(t.chat_template, str)
    t.chat_template = re.sub(r"""strftime_now\(['"]%Y-%m-%d['"]\)""", "'2026-12-17'", t.chat_template)
    t.chat_template = re.sub(r"""strftime_now\(['"]%d %b %Y['"]\)""", "'17 Dec 2026'", t.chat_template)
    t.chat_template = re.sub(
        r"""strftime_now\(['"]%B %d, %Y['"]\)""", "'December 17, 2026'", t.chat_template
    )
    if "strftime_now(" in t.chat_template:
        raise ValueError("unfrozen template", m)
    if t.pad_token_id is None:
        t.pad_token = t.eos_token
    assert t.pad_token_id is not None
    return t


def ids(t, p):
    enc = t.apply_chat_template(
        [{"role": "user", "content": p}],
        tokenize=True,
        return_dict=False,
        add_generation_prompt=True,
        enable_thinking=False,
        thinking=False,
        reasoning_effort="low",
    )
    assert isinstance(enc[0], int)
    return enc


def visible(t, m, tokens):
    if m == "os":
        # Do not release intermediate Harmony messages, even when decoding stops early.
        msg = t.convert_tokens_to_ids("<|message|>")
        start = t.convert_tokens_to_ids("<|channel|>")
        for i, x in enumerate(tokens):
            if x == msg and i >= 2 and tokens[i - 2] == start and t.decode([tokens[i - 1]]) == "final":
                sent = tokens[i + 1 :]
                return t.decode(sent, skip_special_tokens=True), len(sent)
        return "", 0
    return t.decode(tokens, skip_special_tokens=True), len(tokens)


def verify_checkpoint(m):
    from fetch_models import REPOS, inventory

    repo = next(x for x in REPOS if x.endswith("/" + MODEL[m]))
    f = Path("logs", MODEL[m] + ".json")
    if not f.exists():
        f = f.parent / (repo.replace("/", "_") + ".json")
    expected = {x["Path"]: x for x in json.loads(f.read_text())["Data"]["Files"]}
    digests = {}
    for _, key, canonical, size in inventory(repo):
        path = directory(m) / key
        info = expected[key]
        if not path.is_file() or path.stat().st_size != size:
            raise IOError(key)
        code = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(8 * 1024**2), b""):
                code.update(chunk)
        sha = code.hexdigest()
        if info.get("Sha256") and sha != info["Sha256"]:
            raise ValueError("checkpoint checksum mismatch", key)
        digests[key] = dict(
            hash=sha, size=size, revision=info.get("Revision"), matched=bool(info.get("Sha256"))
        )
        if key.endswith(".safetensors"):
            print("sha256", m, key, sha[:12])
    save(f"logs/{m}-digests.json", digests)


def lengths(m, ss):
    t = tokenizer(m)
    started = time.monotonic()
    demo = ids(t, "What is 2+3?")
    print(
        m,
        type(t).__name__,
        t.eos_token_id,
        t.pad_token_id,
        len(demo),
        repr(t.decode(demo)[-122:]),
        flush=True,
    )
    rows = []
    for s in ss:
        counts = {}
        for job in jobs(s, ["first"], m):
            n = len(ids(t, job["prompt"]))
            k = job["card"].split(".")[1]
            counts.setdefault(k, []).append(n)
        for k, v in counts.items():
            rows.append(
                dict(
                    model=m,
                    split=s,
                    kind=k,
                    calls=len(v),
                    minimum=min(v),
                    median=median(v),
                    maximum=max(v),
                    inputs=sum(v),
                    too_long=sum(n + 256 > CONTEXT[m] for n in v),
                )
            )
        print(
            s,
            m,
            sum(r["calls"] for r in rows if r["split"] == s),
            max(r["maximum"] for r in rows if r["split"] == s),
            sum(r["too_long"] for r in rows if r["split"] == s),
            round(time.monotonic() - started, 2),
            flush=True,
        )
    table("inputs_" + m, rows)


if __name__ == "__main__":
    mode = sys.argv[1]
    for m in sys.argv[2:]:
        try:
            if mode == "verify":
                verify_checkpoint(m)
            elif mode == "probe":
                lengths(m, ())
            else:
                lengths(m, ["develop"] if mode == "dev" else OPEN)
        except Exception:
            if mode == "verify":
                raise
            traceback.print_exc()
