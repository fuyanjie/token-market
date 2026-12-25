"""Price a basket of optional corrections jointly, including risk to retained points."""

from .buyers import STOP


def basket(buyer, v, action, retained, gains, *, neutral=False):
    lots = v["options"][action]
    selected = [None] * len(lots)
    total = 0.0
    best = (0.0, 0.0, STOP)
    while True:
        next_order = None
        for i, lot in enumerate(lots):
            if selected[i] is not None:
                continue
            for model in lot["inputs"]:
                change = gains[i].get(model, 0.0)
                if change <= 0:
                    continue
                trial = selected.copy()
                trial[i] = model
                offer = buyer.assign(v, action, trial)
                if not offer:
                    continue
                act, fee, risk, _ = offer
                if sum(s is not None for s in act["shops"]) != sum(m is not None for m in trial):
                    continue
                if neutral:
                    risk = 1.0
                updated = min(1.0, retained + total + change)
                net = buyer.first_risk * (risk * updated - retained) - buyer.loss(fee)
                if (net, -fee) > best[:2]:
                    best = net, -fee, act
                    next_order = trial, total + change
        if next_order is None:
            return best
        selected, total = next_order
