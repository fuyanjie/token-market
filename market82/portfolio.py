"""One randomized controller per fresh wallet. No market or score object is accepted."""

from math import fsum, isfinite
from random import Random
from .buyers import buyer


class Portfolio:
    def __init__(self, distribution, *, seed, factory=buyer):
        if not isinstance(distribution, dict) or not distribution:
            raise ValueError("a non-empty probability map is required")
        names = sorted(distribution)
        weights = [float(distribution[k]) for k in names]
        if any(not isfinite(w) or w < 0 for w in weights) or abs(fsum(weights) - 1) > 1.0e-8:
            raise ValueError("nonnegative finite probabilities must sum to one")
        self.method = Random(seed).choices(names, weights=weights, k=1)[0]
        self.policy = factory(self.method)

    def select(self, view):
        return self.policy.select(view)
