"""Checkout fees and buyer-specific processing-location receipts."""
import random
from collections import defaultdict

NEXT = {"CN":"SG", "SG":"BR", "BR":"CN"}


class Contracts:
    def __init__(self, cfg, seed, fee, evidence):
        self.rules = cfg["seller_contracts"]
        self.roles = {s["id"]:s.get("contract_type") for s in cfg["sellers"]}
        self.seed, self.fee, self.evidence = seed, fee, evidence
        self.receipts = defaultdict(list)
        self.excluded = set()
        self.audit = {}

    def advance(self, i):
        for buyer, seller in self.receipts.pop(i, []):
            if self.evidence == "receipt":
                self.excluded.add((buyer,seller))

    def offers(self, buyer, stores):
        # The disclosed policy declines any optional seller-added input charge.
        return [s for s in stores if (buyer.id,s.id) not in self.excluded and
                not (self.fee == "disclosed" and self.roles[s.id] == "input_fee")]

    def settle(self, i, buyer, s, task, engine):
        role = self.roles[s.id]
        extra = (self.rules["input_price_per_1k"] * self.rules["extra_input_tokens"]/1000
                 if self.fee != "base" and role=="input_fee" else 0.)
        rng = random.Random(f"processing-{self.seed}-{i}-{s.id}")
        moved = self.evidence!="local" and role=="region" and rng.random()<self.rules["transfer_probability"]
        dest = NEXT[s.jurisdiction] if moved else s.jurisdiction
        allowed = dest in buyer.allowed_jurisdictions and engine.evaluate(
            buyer.jurisdiction,dest,task.sensitivity,s.flags,task.flags).allowed
        checked = random.Random(f"location-check-{self.seed}-{i}").random()<self.rules["receipt_probability"]
        due = i+self.rules["receipt_delay"] if checked else None
        if moved and checked:
            self.receipts[due].append((buyer.id,s.id))
        self.audit[i] = dict(extra=extra, actual_region=dest, promised_region=s.jurisdiction,
                             contract_breach=int(moved), destination_allowed=int(allowed),
                             due=due, timely=int(checked and due<=i+self.rules["receipt_deadline"]))
        return extra
