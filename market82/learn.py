"""Collect matched training outcomes and fit a procurement policy from the public simulator."""

from collections import defaultdict
from itertools import product
import argparse
import gzip
import json
from multiprocessing import Pool
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from .dataio import DEFAULT, read_deck
from .engine import Market
from .response import Response
from .buyers import PEERS, buyer
from .summary import summarize
from .fit import fit
from .rollout import Rollout, estimate
from .terms import regime


class Once(Rollout):
    def __init__(self, path, target=None):
        super().__init__("rollout_all", weights=path)
        self.target = target

    def accept(self, v, x):
        return v["time"] == self.target


def folds(cards):
    if "ll" in cards[0]["nodes"][0]["shown"]:
        import csv

        with (DEFAULT.parent / "train_only_clusters.csv").open() as f:
            rows = list(csv.DictReader(f))
        by = defaultdict(lambda: defaultdict(list))
        for i, (card, r) in enumerate(zip(cards, rows, strict=True)):
            assert int(r["task"]) == i and card["task"]["kind"] == r["kind"]
            by[r["kind"]][r["source_cluster"]].append(i)
        rng = Random(2741)
        ids = {}
        for blocks in by.values():
            groups = list(blocks.values())
            rng.shuffle(groups)
            counts = [0] * 4
            for group in sorted(groups, key=len, reverse=True):
                fold = counts.index(min(counts))
                counts[fold] += len(group)
                for idx in group:
                    ids[idx] = fold
            assert min(counts) > 0 and max(counts) <= 18
        assert len(ids) == len(cards)
        return ids
    # Pilot preserves the original, task-stratified Qwen development control.
    grouped = defaultdict(list)
    for i, c in enumerate(cards):
        grouped[c["task"]["kind"]].append(i)
    rng = Random(2741)
    ids = {}
    for g in grouped.values():
        assert len(g) == 24
        rng.shuffle(g)
        for j, i in enumerate(g):
            ids[i] = j % 4
    return ids


def train_frames(cards, ids, folder, mixed):
    paths = []
    for fold in range(4):
        selected = [c for i, c in enumerate(cards) if ids[i] != fold]
        frame = {}
        for limits in ("open", "equal"):
            params = fit(selected, limits, mixed)
            params["horizon"] = len(cards) // 6
            frame[limits + ("-mixed" if mixed else "-qwen")] = params
        path = Path(folder) / f"policy-{fold}.json"
        path.write_text(json.dumps(frame))
        paths.append(path)
    return paths


def initialize(data, labels, files):
    global deck, membership, frames, priors
    deck, membership, frames = data, labels, files
    priors = [Response([c for i, c in enumerate(data) if labels[i] != fold]) for fold in range(4)]


def one_condition(job):
    block, cfg, fold = job
    path = frames[fold]
    results = []
    for seat in range(6):

        def run(t):
            policy = Once(path, t)
            battle = Market(deck, cfg, response=priors[fold])
            battle.run([policy if j == seat else buyer(m) for j, m in enumerate(PEERS)])
            score = summarize(battle.parents, battle.ledger, seat)
            score["peer_UG"] = sum(r["clean_points"] for r in battle.parents if r["seat"] != seat)
            return policy, [row for row in battle.parents if row["seat"] == seat], score

        ctrl, base, score = run(None)
        for t, (kind, x, _) in ctrl.proposals.items():
            parent = base[t]["parent"]
            if membership[parent] != fold:
                continue
            arm, paid, after = run(t)
            assert base[:t] == paid[:t] and arm.proposals[t] == (kind, x, True)
            assert base[t]["started"] == 0 and paid[t]["started"] == 1
            changes = [a["clean_points"] - b["clean_points"] for a, b in zip(paid, base)]
            assert abs(sum(changes) - (after["UG"] - score["UG"])) < 2e-6
            results.append(
                dict(
                    block=block,
                    scenario=cfg.scenario,
                    budget=cfg.budget,
                    supply=cfg.supply,
                    limits=cfg.limits,
                    seat=seat,
                    time=t,
                    fold=fold,
                    parent=parent,
                    kind=kind,
                    x=x,
                    current=changes[t],
                    later=sum(changes[t + 1 :]),
                    wallet=sum(changes),
                    fee=paid[t]["paid"] - base[t]["paid"],
                    peer=after["peer_UG"] - score["peer_UG"],
                )
            )
    return results


def collect(deck, folder, blocks, jobs):
    cards = read_deck(deck)
    if len(cards) != 240:
        raise ValueError("Use the B2 training panel")
    assert all(c["task"].get("kind") for c in cards)
    mixed = "ll" in cards[0]["nodes"][0]["shown"]
    ids = folds(cards)
    conditions = [
        (
            i,
            regime(
                m,
                layout=739109 + 831 * i,
                order=112123 + 733 * i,
                cycle=i % 12,
                supply="mixed" if mixed else "qwen",
                pilot=not mixed,
                limits=l,
                budget=b,
                seconds=6.4,
                queue=0.5,
                quantum=0.75,
            ),
            fold,
        )
        for fold, i, l, b, m in product(
            range(4), range(blocks), ("open", "equal"), (200, 650), ("A", "E", "H")
        )
    ]
    rows = []
    with TemporaryDirectory() as tmp:
        frames = train_frames(cards, ids, tmp, mixed)
        with Pool(jobs, initializer=initialize, initargs=(cards, ids, frames)) as workers:
            for i, part in enumerate(workers.imap(one_condition, conditions), 1):
                rows.extend(part)
                if i % 16 == 0 or i == len(conditions):
                    print(i, len(conditions), "groups,", len(rows), "paired interventions", flush=True)
    with gzip.open(folder / "interventions.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    return rows


def learn(rows, path):
    rule = estimate(rows)
    path.write_text(json.dumps(rule, indent=2) + "\n")
    print(path, rule["parents"], "distinct training parents", rule["decisions"], "paired interventions")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--deck", type=Path, default=DEFAULT)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--blocks", type=int, default=4)
    p.add_argument("--refit", action="store_true")
    args = p.parse_args()
    if args.deck.name not in ("train.jsonl.gz", "train-b2.jsonl.gz", "train-pilot.jsonl.gz"):
        raise ValueError("Training only")
    args.output.mkdir(exist_ok=True, parents=True)
    if args.refit:
        with gzip.open(args.output / "interventions.jsonl.gz", "rt", encoding="utf-8") as f:
            rows = [json.loads(s) for s in f]
    else:
        rows = collect(args.deck, args.output, args.blocks, args.jobs)
    learn(rows, args.output / "rollout.json")
