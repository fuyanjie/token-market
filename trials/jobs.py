"""Compose public orders using ungraded task material. No reference readers."""

from pathlib import Path
from collections import Counter
from dataclasses import asdict
import sys, json, os
from market82.catalog import MODEL, READ, providers
from trials.paths import HISTORY, WORK, OPEN, records, load
from trials.orders import initial, follow, subreport, Request
from trials.bank import caps
from trials.continue_orders import histories
from trials.itemized import isolated
from trials.extension import requests
from trials.events import extra_requests
from trials.tanq_orders import orders
from trials.paper import offers, pick, second
from trials.continue_orders import attainable
from trials.revision import bids

PREVIOUS = "start recall core cross answer verify unit cite cited structured audit tanq".split()


def tasks(s):
    assert s in OPEN
    for key in ("active", "extra", "papers", "tanq"):
        for card, x in load(HISTORY / "work" / f"{s}_{key}.json").items():
            if x["kind"] == "fan":
                x = dict(id=card, kind="fan", q=x["q"], question_only=True)
            assert x["id"] == card and card.split(".")[1] == x["kind"]
            yield x


def first(x):
    k = x["kind"]
    if k in ("sql", "live"):
        yield from requests(x)
        if k == "live":
            yield from extra_requests(x)
    elif k in ("paper", "qasper"):
        yield from offers(x)
    elif k == "tanq":
        yield from orders(x)
    else:
        yield from initial(x)
        if k == "bundle":
            for i in range(1, 7):
                yield subreport(x, [i], f"fix{i}", 256)
                yield isolated(x, i)


# Optional partial builds are subsets of final 'next' and 'check', never surrogates.
MATCHES = {
    "earlycheck": ("q0", "q2", "q4", "q9"),
    "precheck": ("q0", "q2", "q4", "q9", "m3"),
    "midcheck": ("q0", "q2", "q4", "q9", "m3", "ge"),
    "densecheck": ("q0", "q2", "q4", "q9", "m3", "ge", "ll"),
    "dscheck": ("q0", "q2", "q4", "q9", "m3", "ge", "ll", "ds"),
    "oscheck": ("q0", "q2", "q4", "q9", "m3", "ge", "ll", "ds", "os"),
    "check": tuple(MODEL),
}
READERS = {"ahead3": ("q4", "m3"), "ahead4": ("q4", "ge"), "next": READ}


def next_orders(x, bank, stage):
    k = x["kind"]
    if stage in MATCHES:
        if k != "fan":
            return
        d = initial(x)[0]
        texts = {}
        from trials.bank import delivery

        for m in MATCHES[stage]:
            for b in caps(d, m):
                text = delivery(bank, d.prompt, m, b)["output"]
                if text not in texts:
                    texts[text] = True
                    for _, __, req in bids(x, text):
                        yield req
    elif k in ("paper", "qasper"):
        for limit in ("open", "equal"):
            for value in attainable(list(offers(x))[2], bank, READERS[stage], limit):
                selected = pick(x, value)
                if selected:
                    yield second(x, selected)
    elif k in ("wiki", "fin", "tat", "mu", "fan"):
        for _, values in histories(x, bank, READERS[stage]):
            yield from follow(x, values)


def path(s, stage):
    assert (s == "past" and stage == "past") or (s in OPEN and stage in ("first", *READERS, *MATCHES))
    return WORK / f"{s}.{stage}.jsonl"


def ledger(s, m, part="0/1"):
    assert s in (*OPEN, "past") and m in MODEL
    extra = "" if part == "0/1" else ".worker" + part.replace("/", "of")
    return Path("bank") / f"{s}.{m}{extra}.jsonl"


def write(s, stage):
    target = path(s, stage)
    bucket = {}
    types = Counter()
    if stage != "first":
        allowed = providers(READERS[stage]) if stage in READERS else MATCHES[stage]
        # Every predecessor must be a returned output, with the same prefix and service.
        bank = collect(s, allowed)
    for x in tasks(s):
        reqs = first(x) if stage == "first" else next_orders(x, bank, stage)
        for req in reqs:
            key = req.prompt, req.role, req.equal
            if key not in bucket:
                bucket[key] = dict(card=x["id"], **asdict(req))
                types[x["kind"]] += 1
    tmp = target.with_suffix(".staging")
    with tmp.open("w") as f:
        for r in bucket.values():
            print(json.dumps(r, ensure_ascii=False, separators=(",", ":")), file=f)
    if target.exists() and tmp.read_bytes() != target.read_bytes():
        raise RuntimeError("non-matching order set")
    os.replace(tmp, target)
    print(s, stage, dict(types), len(bucket), flush=True)
    for m in MODEL:
        q = jobs(s, [stage], m)
        done = {p for model, p, b in collect(s, [m]) if b == 256}
        print(m, len(q), sum(j["prompt"] in done for j in q), sum(len(j["caps"]) for j in q))


def jobs(s, stages, m):
    out = {}
    for stage in stages:
        for r in records(path(s, stage)):
            card = r.pop("card")
            req = Request(**r)
            wanted = ([256] if m in req.models else []) if stage == "past" else caps(req, m)
            if not wanted:
                continue
            p = req.prompt
            v = out.setdefault(p, dict(card=card, role=req.role, prompt=p, caps=[]))
            v["caps"] = sorted(set(wanted + v["caps"]), reverse=True)
    return list(out.values())


def collect(s, models=MODEL, prior=True, part="0/1"):
    assert s in (*OPEN, "past")
    bank = {}
    for m in models:
        if m.startswith("q") and prior:
            for stage in PREVIOUS:
                f = HISTORY / "bank" / f"{s}-{stage}-{m}.jsonl"
                if not f.is_file():
                    continue
                for r in records(f):
                    assert r["model"] == m
                    r.update(origin="legacy", source=stage, visible=r["out"])
                    if r["cap"] <= 256:
                        bank[m, r["prompt"], r["cap"]] = r
        files = [ledger(s, m)]
        if part == "0/1":
            files += sorted(Path("bank").glob(f"{s}.{m}.worker*.jsonl"))
        else:
            files.append(ledger(s, m, part))
        for f in files:
            if not f.exists():
                continue
            for r in records(f):
                key = m, r["prompt"], r["cap"]
                assert r["model"] == m
                if key in bank:
                    assert r["ids"] == bank[key]["ids"]
                bank[key] = r
    return bank


if __name__ == "__main__":
    stage = sys.argv[1]
    for s in sys.argv[2:]:
        write(s, stage)
