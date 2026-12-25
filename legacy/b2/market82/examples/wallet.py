"""Run the trained finite-wallet policy in an independent Python process."""

from market82.client import serve
from market82.planning import Planner

if __name__ == "__main__":
    serve(Planner("dp"))
