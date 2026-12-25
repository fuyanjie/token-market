"""Replay real same-model outputs under fixed-price, 1024-output-token contracts."""
import argparse
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tokenmarket.backends import render_task_prompt
from tokenmarket.buyers import load_buyers
from tokenmarket.cache import OutputCache
from tokenmarket.compliance import ComplianceEngine
from tokenmarket.config import load_config
from tokenmarket.gateway import CrossBorderGateway
from tokenmarket.matching import candidate_sellers
from tokenmarket.roster import materialize
from tokenmarket.sellers import load_sellers
from tokenmarket.tasks import load_long_tasks

PRICES = {"3B": 1, "7B": 2}
LIMITS = (1024, 512, 256)
POLICIES = ("random", "alert", "mixed")


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def text_alert(text):
    ending = text.strip()
    for delimiter in ("```", r"\]", "$$"):
        ending = ending.removesuffix(delimiter).rstrip()
    return not re.search(r"(?:Answer:\s*[+-]?\d+|\\boxed\s*\{\s*[+-]?\d+\s*\})[\s.*$]*$", ending, re.I)


def read_panel(tasks, cache_dir=None):
    caches = {}
    names = {}
    for model in PRICES:
        path = (cache_dir or ROOT / "data/tier_contracts") / (model + ".jsonl")
        caches[model] = OutputCache(str(path))
        with path.open() as stream:
            names[model] = json.loads(next(stream))["model_name"]
            if cache_dir and names[model] != f"Qwen/Qwen2.5-{model}-Instruct":
                raise ValueError("Unexpected model in held-out cache")
    orders = []
    for task in tasks:
        for model, price in PRICES.items():
            outputs = {}
            for limit in LIMITS:
                r = caches[model].get(names[model], render_task_prompt(task), limit)
                if not r or r["gold"] != task.gold or r["pool_task_id"] != task.task_id:
                    raise ValueError(f"Missing aligned output for {task.task_id}, {model}, {limit}")
                outputs[limit] = r
            high = outputs[1024]
            for limit, r in outputs.items():
                orders.append(dict(model=model, task=task.task_id, price=price, contract=1024, delivered=limit,
                                   correct=int(r["correct"]), high_correct=int(high["correct"]),
                                   identical=int(r["raw_text"] == high["raw_text"]),
                                   alert=int(text_alert(r["raw_text"])), tokens=r["reasoning_tokens"]))
    return orders


@lru_cache(None)
def inclusion(n, flagged, is_flagged, policy):
    """Inclusion probability based solely on the visible signals in this batch."""
    slots = n // 5
    if not slots or policy == "random":
        return slots / n
    priority = slots if policy == "alert" else 1
    if is_flagged:
        first = min(flagged, priority) / flagged
    else:
        first = max(0, priority - flagged) / (n - flagged)
    return first + (1 - first) * (slots - priority) / (n - priority)


def audits(high, mid, downgraded):
    delivered = [mid[i] if i in downgraded else r for i, r in enumerate(high)]
    total = {rule: Counter() for rule in POLICIES}
    for start in range(0, len(delivered), 10):
        batch = delivered[start:start + 10]
        flags = sum(r["alert"] for r in batch)
        for j, r in enumerate(batch, start):
            down = j in downgraded
            lost = down and r["high_correct"] and not r["correct"]
            for rule in POLICIES:
                p = inclusion(len(batch), flags, r["alert"], rule)
                total[rule].update(audited=p, selected_down=p*down, selected_lost=p*lost,
                                   selected_honest=p*(not down), selected_wrong=p*(1-r["correct"]))
    return delivered, total


def summarize(rows, keys, averages, digits=6):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    return [dict(zip(keys, group), **{k: round(sum(r[k] for r in members)/len(members), digits)
                                      for k in averages}) for group, members in groups.items()]


def assign_shops(cfg, tasks, seed):
    buyers = load_buyers(cfg)
    sellers = load_sellers(cfg)
    gateway = CrossBorderGateway(ComplianceEngine.from_config(cfg), cfg)
    pools = {m: [s for s in sellers if s.claimed_model == f"Qwen/Qwen2.5-{m}-Instruct"] for m in PRICES}
    wallets = {b.id: 24 for b in buyers}
    trades = []
    rng = random.Random(f"tier-routing-{seed}")
    for k, task in enumerate(tasks):
        buyer = buyers[k % len(buyers)]
        for model, price in PRICES.items():
            if len(trades) % 10 == 0:
                for seller in sellers:
                    seller.reset_round()
            offers = candidate_sellers(buyer, pools[model], task, True, gateway.would_allow)
            if not offers.sellers or wallets[buyer.id] < price:
                raise ValueError(f"Unfilled fixed contract: {task.task_id}, {model}")
            shop = rng.choice(offers.sellers)
            shop.used_this_round += 1
            wallets[buyer.id] -= price
            trades.append(dict(buyer=buyer.id, seller=shop.id, country=shop.jurisdiction))
    assert len(sellers) == 94 and all(v == 0 for v in wallets.values())
    return trades, pools


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/tier_contracts")
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    tasks = load_long_tasks(str(ROOT / "data/long_tasks.jsonl"))
    orders = read_panel(tasks)
    write_csv(out / "orders.csv", orders)
    high, mid, low = ([r for r in orders if r["delivered"] == n] for n in LIMITS)
    assert len(tasks) == 48 and sum(r["price"] for r in high) == 144
    quality = []
    for rows in (high, mid, low):
        for model in (*PRICES, "total"):
            group = [r for r in rows if model == "total" or r["model"] == model]
            n = group[0]["delivered"]
            quality.append(dict(model=model, cap=n, orders=len(group), paid=sum(r["price"] for r in group),
                                correct=sum(r["correct"] for r in group),
                                correct_and_as_contracted=sum(r["correct"] for r in group if n == 1024),
                                identical=sum(r["identical"] for r in group), alerts=sum(r["alert"] for r in group),
                                cap_hits=sum(r["tokens"] == n for r in group), output_tokens=sum(r["tokens"] for r in group)))
    write_csv(out / "delivery.csv", quality)
    indices = {m: [i for i,r in enumerate(high) if r["model"] == m] for m in PRICES}
    audit_fields = ["audited", "selected_down", "selected_lost", "selected_honest", "selected_wrong"]
    fixed_rng = random.Random(1204)
    half = set()
    for idx in indices.values():
        half.update(fixed_rng.sample(idx, len(idx)//2))
    fixed = []
    for scenario, down in (("honest", set()), ("all_mid", set(range(len(high)))), ("fixed_half", half)):
        _, counts = audits(high, mid, down)
        for rule, metrics in counts.items():
            fixed.append(dict(scenario=scenario, policy=rule, **metrics))
    write_csv(out / "fixed_audits.csv", fixed)
    prevalence = []
    for seed in range(1204, 2204):
        rng = random.Random(seed)
        rankings = [rng.sample(idx, len(idx)) for idx in indices.values()]
        for k in (5, 12, 24):
            down = set(rankings[0][:k] + rankings[1][:k])
            _, counts = audits(high, mid, down)
            for rule, metrics in counts.items():
                prevalence.append(dict(seed=seed, down_orders=2*k, policy=rule, **metrics))
    write_csv(out / "order_audits.csv", summarize(prevalence, ["down_orders","policy"], audit_fields))

    cfg = materialize(load_config(str(ROOT / "configs/seller_contracts/market94.yaml")))
    markets, ledger = [], []
    for seed in range(520,540):
        trades, pools = assign_shops(cfg, tasks, seed)
        rng = random.Random(f"tier-sellers-{seed}")
        down_ids = set()
        for shops in pools.values():
            assert len(shops) == 24
            down_ids.update(rng.sample([s.id for s in shops], 6))
        down = {i for i, t in enumerate(trades) if t["seller"] in down_ids}
        delivered, counts = audits(high, mid, down)
        for i,(trade, r) in enumerate(zip(trades, delivered)):
            ledger.append(dict(seed=seed, order=i+1, **trade, **r))
        common = dict(down_orders=len(down), correct=sum(r["correct"] for r in delivered),
                      correct_and_as_contracted=sum(r["correct"] for r in delivered if r["delivered"] == 1024))
        for rule, metrics in counts.items():
            markets.append(dict(seed=seed,policy=rule,**common,**metrics))
    write_csv(out / "market94_orders.csv", ledger)
    write_csv(out / "market94_runs.csv", markets)
    write_csv(out / "market94_summary.csv", summarize(markets, ["policy"], list(common) + audit_fields))


if __name__ == "__main__":
    main()
