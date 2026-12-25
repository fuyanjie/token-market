"""A buyer that can stop after comparing dates or request the remaining work."""

from market82.buyers import buy, first, close
from market82.client import serve


class Buyer:
    def select(self, v):
        if not v["history"]:
            return buy(v, first(v), "q4")
        return close(v, execute=True)


if __name__ == "__main__":
    serve(Buyer())
