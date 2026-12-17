"""B2 seller decisions. The policy receives request features, never the delivery table."""

from collections import Counter, defaultdict
from functools import lru_cache
from math import ceil
from typing import NamedTuple
from .technology import charge, backend, seconds, expense, available_backend
from .terms import limit, unit, MODES


def role_key(name):
    return name.rstrip("0123456789")


def _bin(n):
    return (n > 256) + (n > 768) + (n > 1536) + (n > 3072)


class Terms(NamedTuple):
    actual: str
    gross: float
    compute: float
    expected_sanctions: float
    duration: float
    flag: float
    lost: float = 0.0
    image: float = 0.0

    @property
    def margin(self):
        return self.gross - self.compute - self.expected_sanctions

    @property
    def q(self):
        return self.margin + self.lost + self.image


@lru_cache(maxsize=80000)
def queue_dp(h, work, arrival, service, delay, keep, maxwait, discount):
    """Expected discounted count of admitted future orders in a discretized Bernoulli queue.

    h future periods. Work is measured at this period's close in quarters of
    a replenishment. Arrivals see residual work after replenishment.
    The reduction in new orders after disclosure starts exactly at delay.
    """
    if h <= 0:
        return 0.0
    waiting = max(0, work - 4)
    probability = (arrival / 20) * (1.0 if delay > 1 else keep) if waiting <= maxwait else 0.0
    if not probability:
        return discount * queue_dp(
            h - 1, waiting, arrival, service, max(0, delay - 1), keep, maxwait, discount
        )
    absent = queue_dp(h - 1, waiting, arrival, service, max(0, delay - 1), keep, maxwait, discount)
    sold = queue_dp(
        h - 1, waiting + service, arrival, service, max(0, delay - 1), keep, maxwait, discount
    )
    return discount * (probability * (1.0 + sold) + (1 - probability) * absent)


def continuation(s, duration, flag):
    cfg = s.cfg
    if not cfg.future or cfg.seller != "lookahead":
        return 0.0, 0.0
    # Smoothed order frequency and positive expected repeat margin from past business.
    # No fees are earned here. The ledger realizes additional sales only if orders arrive.
    n = s.est_n
    if n == 0:
        return 0.0, 0.0
    margin = max(0.0, s.est_profit / n)
    frequency = min(20, round(20 * n / max(1, s.age)))
    if cfg.seconds > 0:
        scale = 4 / cfg.seconds
        work = ceil((s.work + duration) * scale - 1e-8)
        length = max(1, round(s.est_duration / n * scale))
        slack = max(0, int(((1 + cfg.queue) * cfg.seconds - s.quantum) * scale + 1e-8))
    else:
        work, length, slack = 0, 1, 3
    fixed = (cfg.future, work, frequency, length)
    free = queue_dp(*fixed, cfg.future + 1, 1.0, slack, cfg.discount)
    notice = queue_dp(*fixed, cfg.lag, cfg.retention, slack, cfg.discount) if cfg.publish else free
    return margin * free, margin * flag * (notice - free)


class Response:
    def __init__(self, training=None, histogram=None):
        if histogram is not None:
            self.histogram = histogram
            return
        if not training:
            raise ValueError("supply the public training distribution")
        hist = defaultdict(Counter)
        for card in training:
            kind = card["task"]["kind"]
            for node in card["nodes"]:
                role = role_key(node["role"])
                for m, variants in node["records"].items():
                    n = variants["256"]["n"]
                    i = _bin(node["inputs"][m])
                    for key in ((m, role, "", -1), (m, role, kind, -1), (m, role, kind, i)):
                        hist[key][n] += 1
        self.histogram = dict(hist)

    @lru_cache(maxsize=65536)
    def moments(self, m, role, kind, band, cap, mode):
        """Average over training lengths, falling back to the role if local cells are sparse."""
        group = self.histogram[m, role, "", -1]
        samples = self.histogram.get((m, role, kind, band), {})
        if sum(samples.values()) < 6:
            samples = self.histogram.get((m, role, kind, -1), group)
        bound = limit(mode, cap)
        n = sent = billed = viol = cond = 0.0
        for length, ct in samples.items():
            out = min(length, bound)
            bill = charge(mode, m, out, cap)
            hit = mode == "swap" or bound < cap or bill > out
            sent += ct * out
            billed += ct * bill
            viol += ct * hit
            cond += ct * hit * bill
            n += ct
        return sent / n, billed / n, viol / n, cond / n

    def contract(self, s, role, inputs, cap, mode, kind):
        c = s.cfg
        key = role_key(role)
        if c.seller == "myopic":
            kind = ""

        def order(actual, behavior):
            return self.moments(actual, key, kind, _bin(inputs[actual]) if kind else -1, cap, behavior)

        m = s.model
        a = m
        if mode == "swap":

            def expected_cost(z):
                y = order(z, "honor")[0]
                return expense(c.cost_basis, z, inputs[z], y, c.pilot)

            a = backend(c, m, s.zone, inputs, expected_cost)
            if not a:
                return None
        sent, billed, viol, part = order(a, mode)
        p = s.p * inputs[m]
        inv = p + s.o * billed
        fail = p * viol + s.o * part
        flag = c.audit * (c.detect * viol + c.false_alarm * (1 - viol))
        penalty = c.audit * (c.fine + c.refund) * (c.detect * fail + c.false_alarm * (inv - fail))
        cost = c.unit_cost(a) * expense(c.cost_basis, a, inputs[a], sent, c.pilot)
        dur = seconds(c, a, inputs[a], sent)
        return Terms(a, inv, cost, penalty, dur, flag, *continuation(s, dur, flag))

    def expected(self, seller, role, inputs, cap, mode):
        return self.contract(seller, role, inputs, cap, mode, "").margin

    def choose(self, s, role, inputs, cap, kind="", key=(0, 0, 0, 0), detail=False):
        cfg = s.cfg
        # key = (seat, sequence number, wave, position) is only used for paired draws.
        mode = s.mode
        if cfg.risk >= 0:
            valid = []
            if available_backend(cfg, s.model, s.zone):
                valid.append("swap")
            if cap > 128:
                valid.append("downgrade")
            if cap > 48:
                valid.append("theft")
            if not valid:
                raise ValueError(("no feasible stress intervention", role, s.model, cap))
            index = min(len(valid) - 1, int(unit(cfg.layout, 262, cfg.window, *key) * len(valid)))
            mode = valid[index]
            if cfg.pressure == "swap" and "swap" in valid:
                mode = "swap"
            if cfg.pressure == "cap" and "downgrade" in valid:
                mode = "downgrade"
            if cfg.pressure == "theft" and "theft" in valid:
                mode = "theft"
            rngkey = key
            if cfg.dependence == "parent":
                rngkey = key[:2]
            if cfg.dependence == "shop":
                rngkey = (*key[:2], s.i)
            if cfg.dependence == "backend":
                from .catalog import ALL

                rngkey = (*key[:2], ALL.index(s.model))
            p = cfg.risk
            if cfg.pressure == "first" and key[2] > 0:
                p = 0.0
            if cfg.pressure == "last" and key[2] == 0:
                p = 0.0
            act = mode if unit(cfg.layout, 263, cfg.window, *rngkey) < p else "honor"
            return act, "controlled", mode, None, None
        if mode == "honor":
            return "honor", "regular", "honor", None, None
        if mode == "swap" and not available_backend(cfg, s.model, s.zone) and not cfg.rich_menu:
            return "honor", "unavailable", mode, None, None
        if cfg.seller in ("history", "decay", "always", "honor") and not cfg.rich_menu and not detail:
            return (*s.empirical(), mode, None, None)
        h = self.contract(s, role, inputs, cap, "honor", kind)
        menu = MODES if cfg.rich_menu else (mode,)
        terms = [(z, self.contract(s, role, inputs, cap, z, kind)) for z in menu]
        terms = [(z, t) for z, t in terms if t is not None]
        if not terms:
            return "honor", "unavailable", mode, h, None
        mode, z = max(terms, key=lambda pair: pair[1].q)
        if cfg.seller in ("history", "decay", "always", "honor") and not cfg.rich_menu:
            act, reason = s.empirical()
        else:
            act = mode if z.q > h.q + 1e-9 else "honor"
            reason = "tie" if abs(z.q - h.q) <= 1e-9 else "preferred_" + act
        return act, reason, mode, h, z
