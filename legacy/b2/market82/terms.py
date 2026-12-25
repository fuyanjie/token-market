"""B2 experimental contract. A period is an arrival slot, not a generated token."""

from dataclasses import dataclass
from math import isfinite
from .catalog import RATIOS

MODES = ("swap", "downgrade", "theft")
TREATMENTS = {
    "honest": {},
    "joint": dict(zip(MODES, MODES)),
    **{r: {r: r} for r in MODES},
    "cut": {"theft": "cut"},
    "bill": {"theft": "bill"},
    "floor150": {"theft": "floor150"},
    "joint150": {"swap": "swap", "downgrade": "downgrade", "theft": "floor150"},
    **{a + "_" + b: {a: a, b: b} for i, a in enumerate(MODES) for b in MODES[i + 1 :]},
}
TRACES = ("trace2", "trace350002", "trace700002", "trace1050002")
ARRIVALS = ("even", *TRACES)
# frequency, penalty multiple of service bill (not channel fee), public notices
TREATY = {
    "A": (0, 0, False),
    "B": (0.025, 1, False),
    "C": (0.10, 3, False),
    "D": (0.10, 0, True),
    "E": (0.10, 3, True),
    "H": (0, 0, False),
    "silent": (0.10, 0, False),
    "freq": (0.10, 1, False),
    "severity": (0.025, 3, False),
}


def regime(name, **kw):
    a, f, p = TREATY[name]
    return Rules(**(dict(audit=a, fine=f, publish=p, scenario="honest" if name == "H" else "joint") | kw))


@dataclass(frozen=True)
class Rules:
    layout: int = 1903
    order: int = 309
    cycle: int = 0
    supply: str = "mixed"
    scenario: str = "joint"
    pricing: str = "P1"
    price_anchor: float = 8.0
    limits: str = "open"
    budget: int = 650
    capacity: int = 2
    # seconds replenished per period. Zero chooses the fixed-count baseline.
    seconds: float = 0
    quantum: float = 1.0
    # announced maximum planned waiting time as a fraction of period duration
    queue: float = 0
    audit: float = 0.10
    detect: float = 0.90
    false_alarm: float = 0
    publish: bool = True
    lag: int = 4
    reveal: float = 0.2
    fine: float = 3.0
    refund: float = 0.0
    inspect_cost: float = 0
    cost: float = 60.0
    cost_basis: str = "runtime"
    feedback: str = "none"
    rotate: int = 0
    arrivals: str = "even"
    dependence: str = "order"
    seller: str = "context"
    exploration: float = 0.1
    stop_exploring: bool = False
    backend: str = "common"
    geography: str = "original"
    freeze: bool = False
    rich_menu: bool = False
    colocated: bool = True
    pilot: bool = False
    window: int = 0
    # Load a previous trading state only through reset(snapshot=...).
    user_time: int = 0
    discount: float = 0.96
    retention: float = 0.5
    future: int = 8
    risk: float = -1
    pressure: str = "mix"
    budget_mode: str = "wallet"
    verbose: bool = False

    def unit_cost(self, model):
        """Uniform cost in registered markets. Power diagnostics override only this method."""
        return self.cost

    def __post_init__(self):
        for field, values in {
            "dependence": ("order", "shop", "backend", "parent"),
            "cost_basis": ("runtime", "batch", "tariff"),
            "supply": ("mixed", "qwen", "known", "qwen_hi", "no_gl", "no_ds"),
            "scenario": TREATMENTS,
            "arrivals": ARRIVALS,
            "limits": ("open", "equal"),
            "pricing": ("P0", "P1", "P1_ds2", "R1", "R2", "R4", "R8", "P1_train"),
            "feedback": ("none", "sample"),
            "seller": ("history", "decay", "myopic", "context", "lookahead", "always", "honor"),
            "backend": ("common", "fastest"),
            "geography": ("original", "local", "open", "wide"),
            "pressure": ("mix", "cap", "swap", "theft", "first", "last"),
            "budget_mode": ("wallet", "quota", "rolling", "prepay"),
        }.items():
            if getattr(self, field) not in values:
                raise ValueError((field, getattr(self, field)))
        if any(
            not isfinite(x) or x < 0
            for x in (self.fine, self.cost, self.inspect_cost, self.seconds, self.queue, self.budget)
        ):
            raise ValueError("cost, price, load and cash must be nonnegative finite")
        if (
            not 0 <= self.cycle < 12
            or self.lag < 1
            or self.capacity < 1
            or self.price_anchor <= 0
            or self.quantum <= 0
        ):
            raise ValueError("check supply rotation, delay and capacity")
        if self.risk != -1 and not 0 <= self.risk <= 1:
            raise ValueError("invalid controlled risk")
        if not all(
            0 <= x <= 1
            for x in (
                self.detect,
                self.audit,
                self.false_alarm,
                self.reveal,
                self.exploration,
                self.refund,
                self.retention,
                self.discount,
            )
        ):
            raise ValueError("invalid probability")


def reprice(a, b, m, tariff, anchor=8.0):
    if tariff == "P0":
        return a, b
    r = (
        float(tariff[1:])
        if tariff.startswith("R")
        else 2.0
        if tariff == "P1_ds2" and m == "ds"
        else RATIOS[m]
    )
    ratio = anchor if tariff == "P1_train" else 8.0
    x = (ratio * a + b) / (ratio + r)
    return x, r * x


def limit(mode, cap):
    if mode in ("cut", "theft", "floor150"):
        return min(48, cap)
    if mode == "downgrade":
        return min(128, cap)
    return cap


MASK = (1 << 64) - 1


def unit(seed, *coords):
    """Keyed exogenous draws. Do not advance a mutable RNG when policies diverge."""
    x = (seed + 0x9E3779B97F4A7C15) & MASK
    for c in coords:
        x = ((x ^ (c + 0x517CC1B727220A95)) * 0xD6E8FEB86659FD93) & MASK
        x ^= x >> 32
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & MASK
    return (x ^ (x >> 31)) * (1.0 / 2**64)
