"""Enumerate paid successors from attainable deliveries, before attaching any grades."""

import itertools


from market82.catalog import BACKENDS

from trials.bank import delivery

from trials.orders import initial


def attainable(req, bank, which, limit):
    results = {}
    b = req.equal if limit == "equal" else 256
    for m in req.models:
        if m not in which:
            continue
        for actual, bound in [
            (m, b),
            (m, min(48, b)),
            (m, min(128, b)),
            *((z, b) for z in BACKENDS[m] if len(which) > 1 or z.startswith("q")),
        ]:
            value = delivery(bank, req.prompt, actual, bound)
            results[value["output"]] = True
    return tuple(results)


def histories(x, bank, which):
    reqs = initial(x)[2:]
    for budget in ("open", "equal"):
        variants = [attainable(r, bank, which, budget) for r in reqs]
        for choice in itertools.product(*variants):
            yield budget, choice
