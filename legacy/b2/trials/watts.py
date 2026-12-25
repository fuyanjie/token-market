"""Read-only, device-scoped package-power telemetry on public development inputs.
No output text or token ids are recorded; these calls are not evaluation deliveries.
"""

import os, threading, re, time, statistics, subprocess
from trials.service import ids
from trials.paths import table, TABLES
from trials.jobs import jobs


def watts(device):
    t = time.monotonic()
    z = subprocess.run(
        ["hy-smi", "-d", device, "--showpower"], capture_output=True, timeout=5, check=True, text=True
    )
    q = time.monotonic()
    res = re.findall(
        r"HCU\[" + device + r"\]\s*: Average Graphics Package Power \(W\):\s*(\d+(?:\.\d*)?)", z.stdout
    )
    if len(res) != 1:
        raise RuntimeError("unavailable per-device SMI power reading")
    p = float(res[0])
    assert 0 < p < 1000
    return (t + q) / 2, p, q - t


def assess(backend, m, t, a):
    device = os.environ["HIP_VISIBLE_DEVICES"]
    assert device.isdigit() and a.splits == ["develop"] and a.stage == "watts"
    out = TABLES / f"watts_{m}.csv"
    assert not out.exists(), "retain existing measurement"
    source = [u for u in jobs("develop", ["first"], m) if u["role"] == "direct"]
    assert len(source) == 240
    lengths = [600, 2500, 7500]
    selected = [min(source, key=lambda r: abs(len(r["prompt"]) - n)) for n in lengths]
    assert len({r["card"] for r in selected}) == len(lengths)
    prompts = [ids(t, v["prompt"]) for v in selected]
    assert all(0 < len(req) < 5500 for req in prompts) and [len(u) for u in prompts] == sorted(
        map(len, prompts)
    )
    samples = []
    errors = []
    stop = threading.Event()

    def monitor():
        while not stop.is_set():
            try:
                samples.append(watts(device))
            except Exception as exc:
                errors.append(repr(exc))
            stop.wait(0.55)

    def pause(name):
        start = time.monotonic()
        time.sleep(10.0)
        return summary(name, start, time.monotonic(), 0, 0, 0, 0, 0, 0)

    rows = []
    series = []

    def summary(name, start, end, run, w, b, n, force, elapsed):
        # Drop two seconds at the start to avoid contamination by the preceding state.
        vals = [(u - start, v, sec) for u, v, sec in samples if start + 2 <= u < end]
        assert len(vals) >= 5, (name, len(vals), errors[:2])
        v = [y for _, y, _ in vals]
        mean = statistics.mean(v)
        x = len(prompts[w]) if b else 0
        order = len(rows)
        for j, (now, p, duration) in enumerate(vals):
            series.append(dict(model=m, order=order, sample=j, second=now, watt=p, api_seconds=duration))
        rows.append(
            dict(
                model=m,
                order=order,
                run=run,
                phase=name,
                group=w,
                batch=b,
                x=x,
                y=force,
                calls=n,
                wall=end - start,
                generate=elapsed,
                samples=len(v),
                watts=mean,
                median=statistics.median(v),
                sd=statistics.stdev(v),
                low=min(v),
                high=max(v),
            )
        )
        print(m, name, run, w, b, n, round(mean, 2), len(vals), round(end - start, 1), flush=True)

    before = watts(device)
    th = threading.Thread(target=monitor, daemon=True)
    th.start()
    try:
        backend.make([prompts[0]], 32, force=True)
        backend.make([prompts[2]] * 4, 8, force=True)
        pause("idle_before")
        protocol = [(0, 1), (1, 4), (2, 1), (0, 4), (1, 1), (2, 4)]
        for run, ordered in enumerate((protocol, protocol[::-1]), 1):
            for w, b in ordered:
                force = [64, 96, 64][w]
                start = time.monotonic()
                n = 0
                elapsed = 0
                while time.monotonic() - start < 10:
                    _, secs = backend.make([prompts[w]] * b, force, force=True)
                    n += 1
                    elapsed += secs
                summary("steady", start, time.monotonic(), run, w, b, n, force, elapsed)
        pause("idle_after")
    finally:
        stop.set()
        th.join(timeout=8)
    assert not th.is_alive() and not errors, errors[:2]
    assert len(rows) == 14 and rows[-1]["watts"] < statistics.mean(x["watts"] for x in rows[1:-1])
    table("telemetry_" + m, series)
    table("watts_" + m, rows)
    print("power_done", m, len(series), sum(q["batch"] * q["calls"] for q in rows), before[1], flush=True)
