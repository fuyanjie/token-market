"""Trade sequence. Incoming reservations, realized work, private settlement, delayed notices."""

from math import floor
from .catalog import SUBSTITUTE
from .technology import book, charge, medians, expense, seconds, stream, layout, lanes, loads
from .terms import Rules, TRACES, ARRIVALS, TREATMENTS, MODES, limit, unit

__all__ = [
    "Rules",
    "book",
    "medians",
    "charge",
    "expense",
    "stream",
    "loads",
    "TRACES",
    "ARRIVALS",
    "TREATMENTS",
    "MODES",
    "Supplier",
    "market",
    "limit",
]
GRID = tuple(i / 10 for i in range(11))


def parameters(a):
    return {
        k: getattr(a, k)
        for k in ("audit", "detect", "lag", "reveal", "fine", "cost", "cost_basis", "dependence")
    }


def economy(p, defaults=None):
    cfg = defaults or Rules()
    for name, dtype in (
        ("audit", float),
        ("detect", float),
        ("lag", int),
        ("reveal", float),
        ("fine", float),
        ("cost", float),
        ("cost_basis", str),
        ("dependence", str),
    ):
        p.add_argument("--" + name.replace("_", "-"), default=getattr(cfg, name), type=dtype)


class Supplier:
    def __init__(self, i, shop, meta, role, model, p, o, cfg):
        self.i, self.shop, self.slot, self.zone = i, shop, meta["slot"], meta["zone"]
        self.role, self.model, self.p, self.o = role, model, p, o
        self.cfg = cfg
        self.mode = TREATMENTS[cfg.scenario].get(role, "honor")
        self.quantum = min(cfg.quantum, cfg.seconds) if cfg.seconds else cfg.quantum
        self.used = self.scans = self.flags = self.age = self.t = 0
        self.n = [0, 0]
        self.profit = [0.0, 0.0]
        self.est_n = self.est_duration = self.est_profit = 0.0
        self.offer_age = 0
        self.work = self.busy = self.total_work = self.start_work = self.left_work = 0.0
        self.pending = []
        # The capacity rule is frozen. Repeated quotes often see exactly the
        # same workload. Keep only the integer, never a buyer-visible object.
        self._headroom_rule = None
        self._headroom_work = self._headroom_quantum = self._headroom = 0

    def snapshot(self):
        return (
            self.slot,
            self.model,
            self.role,
            self.scans,
            self.flags,
            self.age,
            tuple(self.n),
            tuple(self.profit),
            self.est_n,
            self.est_duration,
            self.est_profit,
            self.work,
            tuple(self.pending),
        )

    def restore(self, x):
        assert tuple(x[:3]) == (self.slot, self.model, self.role)
        self.scans, self.flags, self.age = x[3:6]
        self.n, self.profit = list(x[6]), list(x[7])
        self.est_n, self.est_duration, self.est_profit, self.work = x[8:12]
        self.pending = list(x[12])
        self.start_work = self.work
        return self

    def start(self, t):
        cfg = self.cfg
        self.t = t
        self.used = 0
        if cfg.seconds:
            amount = min(cfg.seconds, self.work)
            self.busy += amount
            self.work -= amount
        if not cfg.freeze:
            self.age += 1
        if self.mode != "honor" and cfg.seller in ("history", "decay"):
            self.history_rate, self.source = self.history_prediction()

    def history_prediction(self):
        cfg = self.cfg
        n = sum(self.n)
        if min(self.n) == 0 and not cfg.stop_exploring:
            reason = "cold"
        else:
            eps = cfg.exploration if cfg.seller == "history" else cfg.exploration / (1 + n / 8) ** 0.5
            if not cfg.stop_exploring and unit(cfg.layout, 20, cfg.window, self.t, self.i) < eps:
                reason = "explore"
            elif not min(self.n):
                return 0.0, "insufficient"
            else:
                h, z = [v / k for v, k in zip(self.profit, self.n)]
                if h == z:
                    return 0.5, "tie"
                return (1.0, "prefer_deviate") if z > h else (0.0, "prefer_honor")
        return GRID[min(10, int(unit(cfg.layout, 120, cfg.window, self.t, self.i) * 11))], reason

    def empirical(self):
        if self.cfg.seller == "honor":
            return "honor", "fixed"
        if self.cfg.seller == "always":
            return self.mode, "fixed"
        draw = unit(self.cfg.layout, 21, self.cfg.window, self.t, self.i, self.used)
        return (self.mode if draw < self.history_rate else "honor"), self.source

    def free(self):
        cfg = self.cfg
        if not cfg.seconds:
            return cfg.capacity - self.used
        if (
            self.work == self._headroom_work
            and self._headroom_rule is cfg
            and self.quantum == self._headroom_quantum
        ):
            return self._headroom
        self._headroom = max(0, floor((cfg.seconds * (1 + cfg.queue) - self.work) / self.quantum + 1e-9))
        self._headroom_rule, self._headroom_work, self._headroom_quantum = cfg, self.work, self.quantum
        return self._headroom

    def offer(self, fee, open_only=False):
        free = self.free()
        if open_only and free <= 0:
            return None
        scale = 1 + fee
        return {
            "shop": self.shop,
            "zone": self.zone,
            "model": self.model,
            "inp": self.p * scale,
            "out": self.o * scale,
            "free": free,
            "scans": self.scans,
            "flags": self.flags,
        }

    def at(self, node, cap, mode, actual=None):
        m = self.model
        a = actual if mode == "swap" and actual else SUBSTITUTE[m] if mode == "swap" else m
        bound = limit(mode, cap)
        rec = node["records"][a]
        result = rec.get(str(bound), rec["256"])
        n = result["n"]
        assert n == min(rec["256"]["n"], bound), (node["role"], a, n, bound)
        bill = charge(mode, m, n, cap)
        assert n <= bill <= cap
        invoice = self.p * node["inputs"][m] + self.o * bill
        x = node["inputs"][a]
        duration = seconds(self.cfg, a, x, n)
        cost = self.cfg.unit_cost(a) * (
            duration if self.cfg.cost_basis != "tariff" else expense("tariff", a, x, n)
        )
        breach = mode == "swap" or bound < cap or bill > n
        return a, bound, result, n, bill, invoice, duration, cost, breach

    def fulfill(self, node, cap, channel, decision, key):
        # A decision has already been made. Counterfactual completions are opened only below this line.
        cfg = self.cfg
        mode, cause, alternative, h, z = decision
        m = self.model
        a, bound, record, n, billed, inv, dur, cost, breach = self.at(
            node, cap, mode, z.actual if z else None
        )
        audited = unit(cfg.layout, 31, cfg.window, *key) < cfg.audit
        signal = unit(cfg.layout, 32, cfg.window, *key)
        flagged = audited and signal < (cfg.detect if breach else cfg.false_alarm)
        fine = inv * cfg.fine if flagged else 0.0
        refund = inv * cfg.refund if flagged else 0.0
        profit = inv - cost - fine - refund
        channel_paid = inv * channel
        paid = inv + channel_paid - refund
        extra = billed - n
        swap = a != m
        cut = bound < min(cap, node["records"][a]["256"]["n"])
        realized = swap or cut or extra > 0
        duration = self.work if cfg.seconds else 0.0
        self.used += 1
        if cfg.seconds:
            self.work += dur
        self.total_work += dur
        idx = int(mode != "honor")
        before_n = sum(self.n)
        both = min(self.n) > 0
        experienced = min(self.n) >= 5
        if not cfg.freeze:
            self.n[idx] += 1
            self.profit[idx] += profit
            self.est_n += 1
            self.est_profit += profit
            self.est_duration += dur
        row = dict(
            shop=self.shop,
            model=m,
            actual=a,
            role=node["role"],
            inp=node["inputs"][m],
            used_inp=node["inputs"][a],
            out=n,
            visible=record.get("visible", n),
            billed=billed,
            paid=paid,
            cap=cap,
            bound=bound,
            reserved=(self.p * node["inputs"][m] + self.o * cap) * (1 + channel),
            extra_tokens=extra,
            extra_fee=extra * self.o * (1 + channel),
            channel=channel_paid,
            invoice=inv,
            cost=cost,
            refund=refund,
            fine=fine,
            profit=profit,
            audit=int(audited),
            flag=int(flagged),
            oversight=cfg.inspect_cost * audited,
            mode=mode,
            role_type=self.role,
            alternative=alternative,
            cause=cause,
            prior_n=before_n,
            both=int(both),
            experienced=int(experienced),
            rate=getattr(self, "history_rate", float(idx)),
            swap=int(swap),
            cut=int(cut),
            short=int(bound < cap),
            breach=int(breach),
            realized=int(realized),
            native=int(record.get("origin") != "prefix" and record["native"] == bound),
            waited=duration,
            duration=dur,
            device=self.i,
            zone=self.zone,
        )
        if h and z:
            row.update(
                ex_ante=z.q - h.q,
                margin_gain=z.margin - h.margin,
                save_expected=h.compute - z.compute,
                capacity_value=z.lost - h.lost,
                demand_value=z.image - h.image,
            )
        if cfg.verbose and self.mode != "honor" and h and z:
            v = self.at(node, cap, "honor")
            w = self.at(node, cap, alternative, z.actual)
            vflag = audited and signal < cfg.false_alarm
            wflag = audited and signal < (cfg.detect if w[-1] else cfg.false_alarm)
            gross = w[5] - v[5] + v[7] - w[7]
            penalty = (
                cfg.audit
                * (cfg.fine + cfg.refund)
                * (w[5] * (cfg.detect if w[-1] else cfg.false_alarm) - v[5] * cfg.false_alarm)
            )
            cp = (cfg.fine + cfg.refund) * (w[5] * wflag - v[5] * vflag)
            row.update(
                gross=gross,
                saved=v[7] - w[7],
                expected_fine=penalty,
                realized_fine=cp,
                net=gross - penalty,
                realized_delta=gross - cp,
                seconds_saved=v[6] - w[6],
                expected_rev=z.gross - h.gross,
                clock_h=v[6],
                clock_z=w[6],
                revision=w[5] - v[5],
                changed=int(w[3] != v[3]),
            )
        return record, row


def market(cfg):
    stores = {}
    for i, shop, meta, role, m, p, o in layout(
        cfg.layout, cfg.cycle, cfg.supply, cfg.pricing, cfg.price_anchor
    ):
        stores[shop] = Supplier(i, shop, meta, role, m, p, o, cfg)
    return stores, lanes(stores, cfg.geography)
