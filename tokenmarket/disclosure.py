"""Public quality signals derived from labels delivered before a purchase."""
from collections import Counter
from statistics import mean

MODES = ('listing', 'rate', 'rate_count', 'tier')


class QualityDisclosure:
    def __init__(self, mode):
        if mode not in (*MODES, 'type_tier'):
            raise ValueError(f"unknown quality disclosure mode: {mode}")
        self.mode = mode
        self.count = Counter()
        self.right = Counter()
        self.type_count = Counter()
        self.type_right = Counter()

    def deliver(self, labels):
        for label in labels:
            sid = label.seller.id
            self.count[sid] += 1
            self.right[sid] += int(label.correct)
            if self.mode == "type_tier":
                key = (sid, label.task.task_type)
                self.type_count[key] += 1
                self.type_right[key] += int(label.correct)

    def evaluate(self, mode, buyer, options, task_type=None):
        # options contain only seller id, listed accuracy and expected invoice.
        scores = {}
        for sid, listed, cost in options:
            n = self.count[sid]
            if mode == 'listing' or not n:
                scores[sid] = listed
            elif mode == 'type_tier':
                key = (sid, task_type)
                prior = self.right[sid] / n
                scores[sid] = (self.type_right[key] + 5 * prior) / (self.type_count[key] + 5)
            elif mode == 'rate_count':
                scores[sid] = (self.right[sid] + 5 * listed) / (n + 5)
            else:
                scores[sid] = self.right[sid] / n
        if mode in ('tier', 'type_tier'):
            # Equal observed rates always receive the same tier. Unrated sellers keep their listing.
            rated = sorted(scores[sid] for sid, _, _ in options if self.count[sid])
            if rated:
                cuts = [rated[(len(rated)-1)*j//3] for j in (1, 2)]
                groups = {}
                for sid, _, _ in options:
                    if self.count[sid]:
                        group = sum(scores[sid] > cut for cut in cuts)
                        groups.setdefault(group, []).append(sid)
                for ids in groups.values():
                    tier_score = mean(scores[sid] for sid in ids)
                    for sid in ids:
                        scores[sid] = tier_score
        return max(options, key=lambda row: (buyer.value_per_correct*scores[row[0]]-row[2],
                                             -row[2],row[0]))[0]

    def choose(self, buyer, candidates, listed, exp_cost, task_type=None):
        by_id = {s.id:s for s in candidates}
        options = [(s.id, listed(s), exp_cost(s)) for s in candidates]
        options = [row for row in options if row[2] <= buyer.remaining]
        if not options:
            return None
        return by_id[self.evaluate(self.mode, buyer, options, task_type)]
