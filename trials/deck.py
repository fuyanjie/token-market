"""Evaluator-only compiler. It is the first component allowed to open gold material."""

from collections import Counter
import sys, time
from market82.catalog import ALL, MODEL, CONTEXT
from market82.dataio import save_deck, read_deck
from market82.tables import reference
from trials.paths import OPEN, HISTORY, WORK, PRIVATE, load, save, table
from trials.jobs import tasks, collect
from trials.compile import compile_card, projection
from trials.structured import compile_extra
from trials.extension import measure
from trials.aggregation import lexical
from trials.citations import build
from trials.tanq_graph import compile_table
from trials.itemized import compile_units
from trials.revision import attach


def validate(c, bank):
    stats = Counter()
    for j, node in enumerate(c["nodes"]):
        p = node["prompt"]
        assert set(node["shown"]) <= set(MODEL) and set(node["shown"]) <= set(node["records"])
        for m, variants in node["records"].items():
            assert m in MODEL and "256" in variants
            stats["services"] += 1
            for name, v in variants.items():
                row = bank[m, p, int(name)]
                assert row["output"] == v["text"] and len(row["ids"]) == v["n"] == row["out"]
                assert row["inp"] == node["inputs"][m] and v["n"] <= v["native"] <= 256
                assert row["inp"] + 256 <= CONTEXT[m]
                v["visible"] = row["visible"]
                v["origin"] = row["origin"]
                assert 0 <= v["visible"] <= v["n"]
                stats[row["origin"]] += 1
                stats["empty"] += int(not v["text"].strip())
                stats["no_final"] += int(v["visible"] == 0 and v["n"] > 0)
                # Policies observe these features, never the score, native branch or identity.
                forbidden = {
                    "score",
                    "actual",
                    "points",
                    "y",
                    "ids",
                    "hits",
                    "truth",
                    "correct",
                    "link",
                    "origin",
                    "answers",
                }
                assert not forbidden.intersection(v["signal"])
                if "filled" in v["signal"]:
                    assert (v["signal"]["filled"], v["signal"]["format_errors"]) == (
                        v["score"]["filled"],
                        v["score"]["extra"],
                    )
    return stats


def compile_all(s, full):
    assert s in OPEN
    root = HISTORY / "private"
    tag = "b2" if full else "pilot"
    if not full and s == "confirm":
        raise ValueError("pilots are development only")
    models = ALL if full else [m for m in ALL if m.startswith("q")]
    bank = collect(s, models)
    refs = load(root / f"{s}_adjudicated.json")
    extra = load(root / f"{s}_extra_ref.json")
    papers = load(root / f"{s}_paper_ref.json")
    tables = load(root / f"{s}_tanq_ref.json")
    sims = load(HISTORY / "work" / f"similarity-{s}.json")
    cards = []
    stats = []
    for x in tasks(s):
        k = x["kind"]
        cid = x["id"]
        if k == "tanq":
            card = compile_table(x, reference(tables[cid], x["attributes"]), bank, full)
        elif k == "paper":
            card = build(x, papers[cid], bank, full)
        elif k in ("sql", "live"):
            card, _ = compile_extra(x, extra[cid], bank, full)
            if k == "sql":
                card["local"] = measure(x, [("direct", lexical(x))], extra[cid])
        else:
            card, _ = compile_card(x, refs[cid], bank, full)
            if k == "fan":
                attach(card, x, refs[cid], bank, full)
            if k == "bundle":
                compile_units(x, refs[cid], bank, full, card)
        card["task"]["similarity"] = sims[cid]
        assert len(sims[cid]) == 24
        stat = validate(card, bank)
        stats.append(
            dict(
                split=s,
                kind=k,
                index=len(cards),
                nodes=len(card["nodes"]),
                edges=len(card["edges"]),
                **{
                    name: stat[name]
                    for name in ("services", "empty", "no_final", "native", "legacy", "prefix")
                },
            )
        )
        cards.append(card)
        if len(cards) % 24 == 0:
            print(s, len(cards), k, flush=True)
    assert len(cards) == 240 and set(Counter(c["task"]["kind"] for c in cards).values()) == {24}
    assert len(set(c["source"] for c in cards)) == 240
    if full:
        save_deck(cards, PRIVATE / f"{s}-{tag}.jsonl.gz")
    numeric = [projection(c) for c in cards]
    for c in numeric:
        assert "source" not in c and "question" not in c
        for n in c["nodes"]:
            assert "prompt" not in n
            assert not any("text" in x for vs in n["records"].values() for x in vs.values())
    save_deck(numeric, WORK / f"{s}-{tag}.jsonl.gz")
    table(f"coverage_{tag}_{s}", stats)
    print(s, tag, "native sources", dict(Counter(r["origin"] for r in bank.values())))
    if not full:
        # On the predecessor Qwen subset, compare direct grades before opening a market.
        previous = read_deck(HISTORY / "work" / f"{s}-tables-mixed.jsonl.gz")
        for old, new in zip(previous, numeric, strict=True):
            assert old["task"]["kind"] == new["task"]["kind"]
            assert old["task"]["similarity"] == new["task"]["similarity"]
            for role, index in new["first"].items():
                before = old["nodes"][old["first"][role]]
                node = new["nodes"][index]
                for m in node["shown"]:
                    a, b = before["records"][m]["256"], node["records"][m]["256"]
                    assert a["score"] == b["score"] and a["signal"] == b["signal"] and a["n"] == b["n"], (
                        k,
                        index,
                        role,
                        m,
                    )
        print("legacy projection matched", len(numeric))
    return numeric


def prepare(scope):
    from market82 import fit, invoice

    cards = read_deck(WORK / f"train-{scope}.jsonl.gz")
    save(WORK / f"invoice-{scope}.json", invoice.fit(cards))
    fit.RATE = "P1"
    fit.train(cards, WORK / f"policy-{scope}.json")
    print("policy ready", scope)


if __name__ == "__main__":
    action = sys.argv[1]
    for s in sys.argv[2:]:
        if action == "train":
            prepare(s)
        elif action in ("pilot", "b2"):
            started = time.monotonic()
            compile_all(s, action == "b2")
            print("seconds", round(time.monotonic() - started, 1))
        else:
            raise ValueError(action)
