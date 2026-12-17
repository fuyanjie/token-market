"""Buy a complete report, then repair only visibly missing rows if there is budget."""

from market82.buyers import buy, STOP
from market82.client import serve


class Buyer:
    def select(self, v):
        if not v["history"]:
            return buy(v, "direct", "q9")
        if "patch" in v["options"]:
            return buy(v, "patch", "q9")
        return STOP


if __name__ == "__main__":
    serve(Buyer())
