"""Run the four verification allocation policies in the paired v9 market."""
import csv
import gzip
import json
import random
import sys
from types import SimpleNamespace
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
import run as base
from tokenmarket.disclosure import QualityDisclosure
from tokenmarket.feedback import Label

base.LOCK = json.loads((base.OUT / "calibration.json").read_text())
FEE = 0.05 * base.LOCK["u"]
ARMS = ("random", "error_risk", "sparse", "decision_value")


@dataclass(frozen=True)
class Ticket:
    index: int
    seller: str
    kind: str
    listed: float
    cross: bool


class Evidence(QualityDisclosure):
    def __init__(self):
        super().__init__("tier")
        self.menus = deque(maxlen=24)
        self.current_listing = {}
        self.seen = Counter()
        self.passed = Counter()

    def evaluate(self, mode, buyer, options, task_type=None):
        self.current_listing = dict((sid, q) for sid, q, _ in options)
        self.menus.append((task_type, buyer.value_per_correct, tuple(options)))
        return super().evaluate(mode, buyer, options, task_type)

    def _record(self, label):
        super()._record(label)
        key = (label.seller.id, label.task.task_type)
        self.seen[key] += 1
        self.passed[key] += int(label.correct)

    def estimate(self, sid, kind, listed):
        key = (sid, kind)
        return (5 * listed + self.passed[key]) / (5 + self.seen[key])

    def value_of_receipt(self, order):
        # A menu is a proxy for a future comparable purchase. Compute the
        # expected increase in best predicted surplus after one binary label.
        key = order.seller, order.kind
        n = 5 + self.seen[key]
        gain = 0.
        for kind, value, options in self.menus:
            if kind != order.kind:
                continue
            candidate = None
            others = []
            for sid, listed, price in options:
                q = self.estimate(sid, kind, listed)
                if sid == order.seller:
                    candidate = (q, price)
                else:
                    others.append(value * q - price)
            if candidate is None or not others:
                continue
            q, price = candidate
            # Use the ticket's probability of passing, even when the listing
            # for this past menu has a different task difficulty.
            p = self.estimate(order.seller, order.kind, order.listed)
            outside = max(others)
            after_pass = value * (n * q + 1) / (n + 1) - price
            after_fail = value * n * q / (n + 1) - price
            # Gain from adapting the action to the result, relative to the
            # best single action under the same predictive distribution.
            adaptive = p * max(after_pass, outside) + (1-p) * max(after_fail, outside)
            fixed = max(p * after_pass + (1-p) * after_fail, outside)
            gain += max(0., adaptive - fixed)
        return gain / len(self.menus)

    def tier_receipt_values(self, batch):
        # A seller's overall tier can affect purchases in any task category.
        menus = []
        for kind, value, options in self.menus:
            buyer = SimpleNamespace(value_per_correct=value)
            before, _ = self.rank_options("tier", buyer, options, kind)
            prices = {sid: cost for sid, _, cost in options}
            menus.append((kind, buyer, options, before, prices))
        values = {}
        for sid in {ticket.seller for ticket in batch}:
            increments = []
            for outcome in (0, 1):
                view = QualityDisclosure("tier")
                view.count = self.count.copy()
                view.right = self.right.copy()
                view.count[sid] += 1
                view.right[sid] += outcome
                gain = 0.
                for kind, buyer, options, before, prices in menus:
                    if sid not in prices:
                        continue
                    after, scores = view.rank_options("tier", buyer, options, kind)
                    if after != before:
                        gain += (buyer.value_per_correct * (scores[after] - scores[before])
                                 + prices[before] - prices[after])
                increments.append(gain / len(menus))
            values[sid] = increments
        return values

    def scores(self, policy, batch, step):
        scores = []
        if policy == "tier_decision_value":
            tier_values = self.tier_receipt_values(batch)
        for order in batch:
            if policy == "error_risk":
                score = 1 - self.estimate(order.seller, order.kind, order.listed)
            elif policy == "sparse":
                score = -self.seen[order.seller, order.kind]
            elif policy in ("decision_value", "tier_decision_value"):
                lag = 4 if order.cross else 0
                useful_steps = max(0, 480 - max(step+1, step+lag))
                if policy == "tier_decision_value":
                    fail, passed = tier_values[order.seller]
                    p = self.estimate(order.seller, order.kind, order.listed)
                    value = (1-p) * fail + p * passed
                else:
                    value = self.value_of_receipt(order)
                score = value * (.2 if order.cross else 1.) * useful_steps
            else:
                score = 0.
            scores.append(score)
        return scores


class VerificationBook(base.Book):
    def __init__(self, seed, policy):
        super().__init__(seed, "C", .2, 4, 0., FEE, base.LOCK["K"])
        self.seed, self.policy = seed, policy
        self.draw = [1.] * 480  # replace automatic feedback with paid selection
        self.history = Evidence()
        self.batch = []
        self.private = {}
        self.events = defaultdict(list)
        self.receipt_draw = [random.Random(f"receipt-{seed}-{i}").random() for i in range(480)]
        self.blocks = 0
        self.fees = 0.
        self.clients = {}

    def admit(self, i, buyer, t):
        # Each buyer must be able to pay for its ticket. At market level
        # at most two tickets in the open batch can be charged.
        cash = self.budget - self.paid - self.held
        required = t["limit"] - FEE + (FEE if len(self.batch) < 2 else 0.)
        return cash + 1e-10 >= required and buyer.remaining + 1e-10 >= t["limit"]

    def advance(self, i):
        self.history.deliver(self.events.pop(i, []))

    def terms(self, task, buyer, seller, audit):
        terms = super().terms(task, buyer, seller, audit)
        terms.update(task=task, seller=seller)
        return terms

    def trade(self, i, buyer, t, correct, revealed, actual, rec):
        assert not revealed
        self.paid += actual
        buyer.spent += FEE
        sid = rec["seller_id"]
        ticket = Ticket(i, sid, rec["task_type"], self.history.current_listing[sid], rec["cross_border"])
        self.batch.append(ticket)
        self.held = min(2, len(self.batch)) * FEE
        self.private[i] = (buyer, t["task"], t["seller"], correct, actual, rec)
        self.clients[buyer.id] = buyer
        rec.update(selected=0, receipt=None, expiry=i+8, batch=self.blocks,
                   close=None, probability=0., score=None, verification_fee=0.)
        if len(self.batch) == 10:
            self.close(i)

    def close(self, step):
        batch = self.batch
        scores = self.history.scores(self.policy, batch, step)
        rng = random.Random(f"verify-{self.seed}-{self.blocks}")
        order = list(range(10))
        rng.shuffle(order)
        random_pair = order[:2]
        explore = rng.random() < .2
        ranked = sorted(order, key=lambda j: -scores[j])
        selected = random_pair if explore or self.policy == "random" else ranked[:2]
        for j, ticket in enumerate(batch):
            buyer, task, seller, correct, cost, rec = self.private.pop(ticket.index)
            above = sum(s > scores[j] for s in scores)
            equal = scores.count(scores[j])
            chance = max(0., min(1., (2-above)/equal))
            rec.update(close=step, score=scores[j], probability=.04 + .8*chance)
            if j not in selected:
                buyer.spent -= FEE
                continue
            self.paid += FEE
            self.fees += FEE
            rec.update(selected=1, verification_fee=FEE)
            if ticket.cross and self.receipt_draw[ticket.index] >= .2:
                continue
            due = step + (4 if ticket.cross else 0)
            rec["receipt"] = due
            # A late label still teaches future buyers, but misses this
            # purchase's proof deadline. Never expose it before arrival.
            self.events[max(step+1, due)].append(Label(ticket.index, due, task, buyer, seller, correct, cost))
        self.blocks += 1
        self.batch = []
        self.held = 0.

    def finish(self, n):
        for buyer, *_ in self.private.values():
            buyer.spent -= FEE
        self.held = 0.
        assert self.paid <= self.budget + 1e-8
        assert all(b.spent <= b.budget + 1e-8 for b in self.clients.values())
        assert abs(sum(b.spent for b in self.clients.values()) - self.paid) < 1e-8


def run_market(seed, policy, book=None):
    cfg = dict(base.cfg_for(seed))
    assert len(cfg["sellers"]) == 40
    if book is None:
        book = VerificationBook(seed, policy)
    cfg["settlement_book"] = book
    previous = base.market.QualityDisclosure
    base.market.QualityDisclosure = lambda mode: book.history
    try:
        rows = base.market.run_single(cfg, "posted_price", "t5_recommender_compliant", seed,
                                      base.BE, base.REP, base.Sink(), base.PK)
    finally:
        base.market.QualityDisclosure = previous
    results = []
    for i, r in enumerate(rows):
        fill = r["status"] == "allowed"
        receipt = r.get("receipt")
        right = int(fill and r["correct"])
        ontime = receipt is not None and receipt <= r["expiry"]
        clean = int(right and r["attack_mode"] == "none")
        results.append(dict(seed=seed, policy=policy, step=i, task=r["task_id"], buyer=r["buyer_id"],
                            kind=r["task_type"], seller=r["seller_id"], price=r["price_per_1k"],
                            cross=r["cross_border"], filled=int(fill), selected=r.get("selected", 0),
                            batch=r.get("batch"), close=r.get("close"), score=r.get("score"),
                            probability=r.get("probability"), receipt=receipt, expiry=r.get("expiry"),
                            returned=int(receipt is not None), wrong_found=int(receipt is not None and not right),
                            ontime=int(ontime), proof=int(ontime and right), proved_clean=int(ontime and clean),
                            late_wrong=int(receipt is not None and not ontime and not right),
                            correct=right, clean=clean, attack=r["attack_mode"],
                            purchase=r["actual_cost"], audit=r["audit_cost"], verify=r.get("verification_fee", 0.)))
    assert len(results) == 480
    counts = dict((k, sum(r[k] for r in results)) for k in
                  "filled selected returned wrong_found ontime proof proved_clean late_wrong correct clean purchase audit verify".split())
    assert counts["selected"] == 2 * (counts["filled"] // 10)
    assert abs(counts["selected"] * FEE - counts["verify"]) < 1e-8
    assert abs(book.paid - sum(counts[k] for k in ("purchase", "audit", "verify"))) < 1e-8
    for b in range(book.blocks):
        batch = [r for r in results if r["batch"] == b]
        assert sum(r["selected"] for r in batch) == 2 and len(batch) == 10
        assert abs(sum(r["probability"] for r in batch) - 2.) < 1e-8
    return results, dict(seed=seed, policy=policy, requests=480, paid=book.paid, **counts)


def write_csv(name, rows, out=OUT):
    with (out/name).open("w") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main(arms=ARMS, out=OUT):
    markets = []
    with gzip.open(out/"orders.csv.gz", "wt") as f:
        writer = None
        for seed in base.TEST:
            expected = None
            for policy in arms:
                rows, totals = run_market(seed, policy)
                ids = [(r["task"], r["buyer"], r["kind"]) for r in rows]
                assert expected is None or ids == expected
                expected = ids
                if writer is None:
                    writer = csv.DictWriter(f, rows[0])
                    writer.writeheader()
                writer.writerows(rows)
                markets.append(totals)
            print(seed, flush=True)
    write_csv("markets.csv", markets, out)
    groups = {a:[r for r in markets if r["policy"] == a] for a in arms}
    rng = np.random.default_rng(3001)
    ix = rng.integers(0, len(base.TEST), (10000,len(base.TEST)))
    summary = []
    for a, group in groups.items():
        totals = {k:sum(row[k] for row in group) for k in group[0] if k not in ("seed","policy")}
        delta = np.array([r["clean"]-b["clean"] for r,b in zip(group,groups["random"])])
        lo,hi = np.percentile(delta[ix].mean(axis=1)/4.8, [2.5,97.5])
        summary.append(dict(policy=a, **totals, clean_delta=sum(delta), delta_per100=sum(delta)/96,
                            lower_per100=lo, upper_per100=hi))
    write_csv("summary.csv", summary, out)

if __name__ == "__main__":
    main()
