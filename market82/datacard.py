"""Recompute a non-identifying data card in an installed SDK. Standard library only.

Read exactly two allowlisted numeric files. Emit schema, volume and provenance, no text,
realized quality labels, action values, per-record lengths, or indices of any task.
"""

from pathlib import Path
from collections import Counter
import hashlib, csv, sys, json, io, math
from .dataio import DEFAULT, read_deck
from .catalog import MODEL, FAMILY, CONTEXT

SOURCES = {
    "mu": "MuSiQue",
    "fan": "FanOutQA",
    "fin": "FinQA",
    "wiki": "2WikiMultihopQA",
    "tat": "TAT-QA",
    "bundle": "TAT-QA",
    "sql": "WikiSQL",
    "live": "LiveSum",
    "paper": "Qasper",
    "tanq": "TANQ",
}
SHAPES = {
    "root": "nodes first task local edges",
    "task": "kind words percentage numbers grid_rows rows similarity columns documents",
    "node": "role inputs shown records equal draft",
    "edge": "next choice executable",
    "outcome": "origin native n visible signal score link verify",
    "signal": "cells chars dated entries filled format_errors items lines missing numbers option pairs quoted valid",
}
ORIGINS = ("legacy", "native", "prefix", "synthetic")


def require(ok, stage):
    if not ok:
        raise ValueError("Cannot verify " + stage)


def scan(path, active):
    d = read_deck(path)
    require(len(d) == 240, "deck size")
    spans = {k: Counter() for k in SOURCES}
    keys = {k: set() for k in (*SHAPES, "score")}
    services = {k: Counter() for k in active}
    versions = Counter()

    def include(level, r):
        require(
            type(r) == dict and (level == "score" or set(r) <= set(SHAPES[level].split())),
            "structure " + level,
        )
        keys[level].update(r)

    for card in d:
        include("root", card)
        include("task", card["task"])
        t = card["task"]
        k = t["kind"]
        require(
            k in spans and len(t["similarity"]) == 24 and all(math.isfinite(z) for z in t["similarity"]),
            "query",
        )
        s = spans[k]
        ns = card["nodes"]
        intro = card["first"]
        require(all(type(i) == int and 0 <= i < len(ns) for i in intro.values()), "entry")
        require(set(ns[intro["direct"]]["shown"]) == set(active), "direct services")
        s.update(
            dict(
                parents=1,
                nodes=len(ns),
                first=len(intro),
                edges=len(card["edges"]),
                local=int("local" in card),
            )
        )
        for edge in card["edges"].values():
            include("edge", edge)
            require(
                all(type(i) == int and 0 <= i < len(ns) for i in edge["next"].values()), "subsequent node"
            )
        for node in ns:
            include("node", node)
            require(set(node["shown"]) <= set(node["records"]) <= set(active), "offer")
            s["shown"] += len(node["shown"])
            for m, variants in node["records"].items():
                stat = services[m]
                count = node["inputs"][m]
                require(0 < count and count + 256 <= CONTEXT[m] and "256" in variants, "length")
                stat["listed"] += int(m in node["shown"])
                stat["max_input"] = max(count, stat["max_input"])
                s["service_nodes"] += 1
                stat["service_nodes"] += 1
                root = variants["256"]
                for u, r in variants.items():
                    include("outcome", r)
                    include("signal", r["signal"])
                    include("score", r["score"])
                    require(
                        not set(r["signal"]).intersection(
                            ("y", "score", "points", "ids", "link", "verify")
                        ),
                        "receipt",
                    )
                    origin = r["origin"]
                    require(origin in ORIGINS and 1 <= int(u) <= 256, "cap")
                    require(
                        0 <= r["visible"] <= r["n"] == min(root["n"], int(u))
                        and r["n"] <= r["native"] <= 256,
                        "delivery",
                    )
                    require(r["visible"] == r["n"] or m == "os", "channel")
                    stat[origin] += 1
                    if int(u) == 256:
                        stat["generated"] += r["n"]
                        stat["display"] += r["visible"]
                        stat["empty_channel"] += int(not r["visible"])
                    s["rows"] += 1
                    stat["rows"] += 1
                    versions[u] += 1
    require(all(s["parents"] == 24 for s in spans.values()), "balanced panel")
    require(
        sum(z["rows"] for z in spans.values())
        == sum(versions.values())
        == sum(z["rows"] for z in services.values()),
        "card counts",
    )
    require(sum(z["service_nodes"] for z in spans.values()) == versions["256"], "primary records")
    for state in services.values():
        require(sum(state[g] for g in ORIGINS) == state["rows"], "origins")
        for o in ORIGINS:
            state[o] += 0
    return dict(
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        parents=len(d),
        schema={k: sorted(keys[k]) for k in keys},
        by_kind=spans,
        by_service=services,
        stored_records_by_cap=versions,
    )


def describe(location, scope):
    root = Path(location)
    require(scope in ("pilot", "b2"), "scope")
    settings=json.loads((root/"run.json").read_text()) if (root/"run.json").is_file() else {}
    active = [m for m in MODEL if scope == "b2" or m.startswith("q")]
    train = scan(root / "train.jsonl.gz", active)
    develop = scan(root / "dev-main.jsonl.gz", active)
    rates = list(csv.DictReader(io.StringIO((root / "shop_tariffs82.csv").read_text("utf-8-sig"))))
    market = json.loads((root / "market.json").read_text())
    require(len(rates) == 82 and sum(r["model"] == "Mock" for r in rates) == 12, "market")
    require(
        len(market["buyers"]) == 6
        and len(market["shops"]) == 70
        and all(set(s) == {"zone", "level", "inp", "out"} for s in market["shops"]),
        "slots",
    )
    return dict(
        name="Token Market",
        version="0.4.0",
        scope=scope,
        unit="one task, evaluated in a wallet of 40 arrivals at one of six seats",
        language="en",
        format="UTF-8 gzip JSON Lines",
        protocol=settings,
        source_kinds={k: (v if k=="fan" and settings.get("mode","").startswith("hybrid-") else "synthetic") for k,v in SOURCES.items()} if (root/"synthetic.json").exists() else SOURCES,
        sources=(0 if settings.get("mode")=="synthetic" else 1) if (root/"synthetic.json").exists() else len(set(SOURCES.values())),
        panels={"train": train, "develop": develop},
        listing_slots=82,
        trading_slots=70,
        seats=6,
        cycle=12 if scope == "b2" else 1,
        models={m: MODEL[m] for m in active},
        model_families=len(set(FAMILY[m] for m in active)),
        fields="market82/DATA.md",
        terms="market82/NOTICE.md",
        access="local exercise only",
        blind_test=False,
        synthetic_market=True,
        evaluation="Numeric development profiles include supervision. A participant receives only observations.",
        counts="Graph occurrences, not independent generations. Totals at cap 256 use all service placements.",
    )


def build(files, scope):
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        for f in ("train.jsonl.gz", "dev-main.jsonl.gz", "shop_tariffs82.csv", "market.json"):
            (Path(tmp) / f).write_bytes(files["market82/data/" + f])
        data = describe(tmp, scope)
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def main(args):
    if args not in ([], ["--check"]):
        raise SystemExit("Use python -m market82.datacard [--check]")
    root = DEFAULT.parent
    saved = json.loads((root / "profile.json").read_text())
    fresh = describe(root, saved["scope"])
    require(fresh == saved, "archived data profile")
    if args:
        print(
            "profile verified",
            fresh["scope"],
            len(fresh["models"]),
            fresh["sources"],
            *(fresh["panels"][k]["parents"] for k in ["train", "develop"]),
        )
    else:
        print(json.dumps(fresh, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1:])
