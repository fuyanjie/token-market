"""Hold the first supplier fixed and change only the destination of the second financial order."""

from .buyers import STOP, buy, quote, reliability
from .planning import Integrated, WEIGHTS


def second_shop(view, model):
    lots = view["options"].get("pair")
    if not lots or not all(model in lot["inputs"] for lot in lots):
        return None
    shops = [s for s in view["offers"] if s["model"] == model]

    def rank(s):
        hold = sum(quote(lot, s) for lot in lots)
        return hold / max(0.1, reliability(s)), hold, s["shop"]

    first = min((s for s in shops if s["free"] >= 2), key=rank, default=None)
    if first is None:
        return None
    second = min((s for s in shops if s["shop"] != first["shop"]), key=rank, default=None)
    if second is None:
        return None
    hold = quote(lots[0], first) + max(quote(lots[1], s) for s in (first, second))
    if hold > view["money"] + 1e-7:
        return None
    return first["shop"], second["shop"]


class GroupBuyer:
    def __init__(self, method, weights=WEIGHTS):
        _, self.route, self.service = method.split("_")
        from .catalog import FINAL

        if self.service not in FINAL:
            raise ValueError("Select a listed middle or upper level contract")
        self.other = Integrated("integrated", weights)

    def select(self, v):
        if v["task"]["kind"] != "bundle":
            return self.other.select(v)
        if v["history"]:
            return STOP
        if self.route != "single":
            pair = second_shop(v, self.service)
            if pair:
                a, b = pair
                return dict(buy="pair", shops=[a, b if self.route == "apart" else a])
        return buy(v, "direct", self.service, safe=True)
