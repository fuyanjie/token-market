"""Public quality signals derived from labels delivered before a purchase."""
from collections import Counter
from statistics import mean

MODES = ('listing', 'rate', 'rate_count', 'tier')


WINDOW_MODES = ('window_best', 'window_pool', 'window_first')


class QualityDisclosure:
    def __init__(self, mode):
        if mode not in (*MODES, 'type_tier', *WINDOW_MODES):
            raise ValueError(f"unknown quality disclosure mode: {mode}")
        self.mode = mode
        self.count = Counter()
        self.right = Counter()
        self.type_count = Counter()
        self.type_right = Counter()
        if mode in WINDOW_MODES:
            self.step = -1
            self.windows = [QualityDisclosure('type_tier') for _ in range(3)]

    def deliver(self, labels):
        if self.mode in WINDOW_MODES:
            self.step += 1
            if self.step > 240:
                return
            if self.step:
                self.windows[(self.step - 1) // 80].deliver(labels)
            if self.step == 240 and self.mode != 'window_pool':
                for label in labels:
                    self._record(label)
                self._select_window()
                return
        for label in labels:
            self._record(label)

    def _select_window(self):
        for sid in list(self.count):
            history = self.windows[0]
            if self.mode == 'window_best':
                history = max((w for w in self.windows if w.count[sid]),
                              key=lambda w: w.right[sid] / w.count[sid])
            self.count[sid], self.right[sid] = history.count[sid], history.right[sid]
            for key in [key for key in self.type_count if key[0] == sid]:
                self.type_count[key] = history.type_count[key]
                self.type_right[key] = history.type_right[key]

    def _record(self, label):
        sid = label.seller.id
        self.count[sid] += 1
        self.right[sid] += int(label.correct)
        if self.mode == "type_tier" or self.mode in WINDOW_MODES:
            key = (sid, label.task.task_type)
            self.type_count[key] += 1
            self.type_right[key] += int(label.correct)

    def rank_options(self, mode, buyer, options, task_type=None):
        if mode in WINDOW_MODES:
            mode = 'type_tier'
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
        chosen = max(options, key=lambda row: (buyer.value_per_correct*scores[row[0]]-row[2],
                                             -row[2],row[0]))[0]

        return chosen, scores

    def evaluate(self, mode, buyer, options, task_type=None):
        chosen, scores = self.rank_options(mode, buyer, options, task_type)
        self.last_score = scores[chosen]
        return chosen

    def choose(self, buyer, candidates, listed, exp_cost, task_type=None):
        by_id = {s.id:s for s in candidates}
        options = [(s.id, listed(s), exp_cost(s)) for s in candidates]
        options = [row for row in options if row[2] <= buyer.remaining]
        if not options:
            return None
        return by_id[self.evaluate(self.mode, buyer, options, task_type)]
