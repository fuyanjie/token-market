"""A single-seat training episode using the same event loop and scoring as the evaluator."""

from .buyers import PEERS, buyer
from .engine import Market, SEATS
from .summary import summarize
from .supply import Rules


class Episode:
    """reset and step yield only the focal buyer's observations, ending with None."""

    def __init__(
        self,
        cards,
        rules=Rules(),
        seat=0,
        *,
        peers=PEERS,
        text=False,
        shock=None,
        waive=False,
        response=None,
    ):
        if seat not in range(SEATS) or len(peers) != SEATS:
            raise ValueError("Choose one of six seats")
        self.seat = seat
        self.peers = peers
        self._market = Market(cards, rules, text, shock=shock, waive=waive, response=response)
        self.score = None
        self.statements = []

    def reset(self, budgets=None):
        self.score = None
        self.statements = []
        self._others = [buyer(p) if s != self.seat else None for s, p in enumerate(self.peers)]
        return self._next(self._market.reset(budgets))

    def step(self, action):
        return self._next(self._market.step(action))

    def _next(self, view):
        while view is not None:
            who = view["seat"]
            if who == self.seat:
                return view
            view = self._market.step(self._others[who].select(view))
        parents, orders = self._market.parents, self._market.ledger
        self.statements = self._market.statements[self.seat]
        focal = summarize(parents, orders, self.seat)
        focal.update(
            peer_G=sum(row["g"] for row in parents) - focal["G"],
            peer_UG=sum(row["clean_points"] for row in parents if row["seat"] != self.seat),
            profit=sum(row["profit"] for row in orders),
        )
        self.score = focal
        return None
