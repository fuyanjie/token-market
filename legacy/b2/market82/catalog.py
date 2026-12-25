"""B2 service contracts. Tiers identify price strata, never capability rankings."""

MODEL = {
    "q0": "Qwen3.5-0.8B",
    "q2": "Qwen3.5-2B",
    "m3": "Ministral-3-3B-Instruct-2512",
    "q4": "Qwen3.5-4B",
    "ge": "gemma-3-4b-it",
    "ll": "Meta-Llama-3.1-8B-Instruct",
    "q9": "Qwen3.5-9B",
    "ds": "DeepSeek-V2-Lite-Chat",
    "gl": "GLM-4.7-Flash",
    "os": "gpt-oss-20b",
}
TIERS = (("q0",), ("q2", "m3"), ("q4", "ge", "ll"), ("q9", "ds", "gl", "os"))
LEVEL = {m: i for i, ms in enumerate(TIERS) for m in ms}
FAMILY = {
    **{m: "Qwen" for m in MODEL if m.startswith("q")},
    "m3": "Ministral",
    "ge": "Gemma",
    "ll": "Llama",
    "ds": "DeepSeek",
    "gl": "GLM",
    "os": "GPT-OSS",
}
ALL = tuple(MODEL)
SUBSTITUTE = {m: TIERS[i - 1][0] for m, i in LEVEL.items() if i > 0}
BACKENDS = {m: TIERS[i - 1] if i else () for m, i in LEVEL.items()}
MID, HIGH = TIERS[2:]
READ = MID
FINAL = MID + HIGH
RATIOS = dict(zip(ALL, (3, 3, 1, 3, 1.25, 2, 8, 4, 0.40 / 0.0605, 5)))
CONTEXT = {m: 32768 for m in MODEL}


def providers(names, full=True):
    return tuple(
        m
        for m in MODEL
        if m in names or any(m in (BACKENDS[v] if full else (SUBSTITUTE.get(v),)) for v in names)
    )
