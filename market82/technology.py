"""B2 deterministic metering, tariff transformations and region-preserving rotations."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import median
import random, csv, json
from .catalog import LEVEL, TIERS, BACKENDS, SUBSTITUTE
from .terms import reprice

DATA = Path(__file__).parent / "data"


@lru_cache
def read(name):
    return json.loads((DATA / name).read_text())


@lru_cache
def book():
    b = json.loads((DATA / "market.json").read_text())
    with (DATA / "shop_tariffs82.csv").open(newline="") as f:
        listing = list(csv.DictReader(f))
    active = [x for x in listing if x["model"] != "Mock"]
    if len(listing) != 82 or len(active) != 70:
        raise ValueError("invalid active slots")
    for r, x in zip(b["shops"], active, strict=True):
        assert (r["zone"], r["inp"], r["out"], r["level"]) == (
            x["country"],
            float(x["input_cny_per_million"]),
            float(x["output_cny_per_million"]),
            ("0.5B", "1.5B", "3B", "7B").index(x["model"]),
        )
        r["slot"] = x["shop"]
    if "counts" in b:
        # The source contains category totals, never an official role-by-slot list.
        pools = {
            k: [typ for typ, n in sorted(dd.items()) for _ in range(n)] for k, dd in b["counts"].items()
        }
        for s in b["shops"]:
            s["group"] = pools[s["zone"] + str(s["level"])].pop()
        assert not any(pools.values())
    b["listing"] = listing
    b["floor"] = read("meter.json")
    return b


def charge(mode, m, out, cap):
    floor = book()["floor"][LEVEL[m]] if mode in ("bill", "theft") else 150 if mode == "floor150" else 0
    return min(cap, max(out, floor))


@lru_cache
def medians():
    return tuple(
        tuple(median(r[f] for r in book()["shops"] if r["level"] == j) for f in ("inp", "out"))
        for j in range(4)
    )


@lru_cache(maxsize=64)
def typical(m, tariff="P1", anchor=8.0):
    prices = [
        reprice(r["inp"], r["out"], m, tariff, anchor) for r in book()["shops"] if r["level"] == LEVEL[m]
    ]
    return tuple(median(z) for z in zip(*prices))


@lru_cache(maxsize=64)
def rates(m, basis="runtime", pilot=False):
    kind = "batch" if basis == "batch" else "runtime"
    return tuple(read(("pilot_" if pilot else "") + kind + ".json")[m])


def seconds(cfg, m, x, y):
    a, b, c = rates(m, cfg.cost_basis, cfg.pilot)
    return a + b * x + c * y


def expense(basis, actual, inp, out, pilot=False):
    if basis == "tariff":
        p, q = medians()[LEVEL[actual]]
        return p * inp + q * out
    a, b, c = rates(actual, basis, pilot)
    return a + b * inp + c * out


def stream(seed, kind, t=0, s=0, pos=0):
    return random.Random(((((seed * 100 + kind) * 100000 + t) * 1000 + s) * 10000 + pos))


OFFSETS = {"CN": (0, 0, 0, 0), "SG": (0, 1, 1, 2), "BR": (0, 0, 2, 1)}


@lru_cache(maxsize=256)
def placement(seed):
    groups = defaultdict(list)
    rows = book()["shops"]
    for i, r in enumerate(rows):
        groups[r["zone"], r["level"]].append(i)
    perm = [list(t) for t in TIERS]
    slots = list(range(len(rows)))
    stream(seed, 12).shuffle(slots)
    if seed != 0:
        for j, t in enumerate(perm):
            stream(seed, 71, s=j).shuffle(t)
    designs = [None] * len(rows)
    for (zone, lvl), idx in groups.items():
        ids = sorted(idx, key=lambda i: rows[i]["slot"])
        pool = sorted(rows[i]["group"] for i in ids)
        stream(seed, 11, s=min(ids)).shuffle(pool)
        for j, i in enumerate(ids):
            base = j + OFFSETS[zone][lvl]
            designs[i] = (i, f"v{slots[i]:02d}", rows[i], pool[j], tuple(perm[lvl]), base)
    return tuple(designs)


def service_set(cfg, i):
    if cfg.supply == "qwen":
        return TIERS[i][:1]
    if cfg.supply == "qwen_hi" and i == 3:
        return ("q9",)
    if cfg.supply == "known" and i == 3:
        return ("q9", "os")
    if cfg.supply == "no_gl" and i == 3:
        return ("q9", "ds", "os")
    if cfg.supply == "no_ds" and i == 3:
        return ("q9", "gl", "os")
    return TIERS[i]


@lru_cache(maxsize=4096)
def layout(seed, cycle, supply, tariff, anchor):
    rows = []
    for i, shop, meta, role, models, base in placement(seed):
        level = meta["level"]
        m = models[(base + cycle) % len(models)]
        if supply == "qwen" or (supply == "qwen_hi" and level == 3):
            m = TIERS[level][0]
        if supply in ("known", "no_ds") and m == "ds":
            m = "q9"
        if supply in ("known", "no_gl") and m == "gl":
            m = "q9"
        p, o = reprice(meta["inp"], meta["out"], m, tariff, anchor)
        rows.append((i, shop, meta, role, m, p, o))
    return tuple(rows)


def available_backend(cfg, m, zone):
    return LEVEL[m] > 0 and (cfg.colocated or not (zone == "BR" and LEVEL[m] == 1))


def backend(cfg, m, zone, inputs, expect):
    if not available_backend(cfg, m, zone):
        return None
    if cfg.backend == "common":
        a = SUBSTITUTE[m]
        return a if a in inputs else None
    eligible = [z for z in BACKENDS[m] if z in inputs and z in service_set(cfg, LEVEL[z])]
    return min(eligible, key=lambda v: expect(v), default=None)


def lanes(stores, geography):
    channels = []
    for buyer in book()["buyers"]:
        home = buyer["home"]
        allowed = (
            [home] if geography == "local" else buyer["allowed"] if geography == "original" else OFFSETS
        )
        channels.append(
            {
                k: 0 if geography == "wide" else book()["channels"].get(home + "->" + s.zone, 0.0)
                for k, s in sorted(stores.items())
                if s.zone in allowed
            }
        )
    return channels


@lru_cache
def loads(trace):
    with (DATA / "loads.csv").open(newline="") as f:
        return tuple(int(r[trace]) for r in csv.DictReader(f))
