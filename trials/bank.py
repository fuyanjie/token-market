"""Lookup by the exact rendered request. Never substitute an unmatched answer."""

from market82.catalog import BACKENDS


def caps(req, model):
    limits = set()
    for shown in req.models:
        bounds = {256, req.equal}
        if req.role == "skim":
            bounds.add(160)
        if req.role.startswith("item"):
            # Names shared by lists of different sizes can recur in later deployments.
            bounds.update(208 // n for n in range(1, 8))
        for bound in bounds:
            if shown == model:
                limits.add(bound)
                if bound > 0:
                    limits.update((min(48, bound), min(128, bound)))
            if model in BACKENDS[shown]:
                limits.add(bound)
    return sorted(limits, reverse=True)


def delivery(bank, prompt, m, cap):
    root = bank[m, prompt, 256]
    if root["out"] <= cap:
        return root
    z = bank[m, prompt, cap]
    assert len(z["ids"]) == cap and z["ids"] == root["ids"][:cap]
    return z
