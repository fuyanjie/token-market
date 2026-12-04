"""Buyer decisions from public feedback, received deliveries and a declared task purpose."""
from collections import Counter
from .disclosure import QualityDisclosure


def utility(mode, value, high, correct, accepted, cost, cfg):
    if mode == "acceptance":
        return value * (cfg["acceptance_value_share"] * accepted +
                        cfg["extra_correct_value_share"] * correct) - cost
    loss = value * cfg["wrong_loss_share"] if mode == "loss" and high else 0.
    return value * correct - loss * (1 - correct) - cost


class PurposeDisclosure(QualityDisclosure):
    def __init__(self, cfg):
        super().__init__("rate_count")
        self.cfg = cfg
        self.mode_name = cfg["mode"]
        self.seen = Counter()
        self.accepted = Counter()

    def observe(self, buyer, seller, accepted):
        key = buyer, seller
        self.seen[key] += 1
        self.accepted[key] += int(accepted)

    def decide(self, buyer, options, high):
        best = None
        weight = self.cfg["history_prior_count"]
        for sid, listing, bill in options:
            if bill > buyer.remaining:
                continue
            p = (self.right[sid] + weight * listing) / (self.count[sid] + weight)
            key = buyer.id, sid
            a = (self.accepted[key] + weight * .5) / (self.seen[key] + weight)
            score = utility(self.mode_name, buyer.value_per_correct, high, p, a, bill, self.cfg)
            candidate = (score, -bill, sid)
            if best is None or candidate > best:
                best = candidate
        if best is None:
            return None, "MKT-BUDGET-EXHAUSTED"
        fallback = -buyer.value_per_correct * self.cfg["fallback_time_cost_share"]
        if self.mode_name != "mandatory" and best[0] <= fallback:
            return None, "BUYER-DECLINED"
        return best[2], None
