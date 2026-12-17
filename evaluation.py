"""Example for programmatic users. Standard library only."""

from market82.dataio import panel
from market82.terms import regime
from market82.episode import Episode
from market82.buyers import buyer

deck = panel(split="develop")
control = "ll" not in deck[0]["nodes"][0]["shown"]
config = regime(
    "E", seconds=6.4, queue=0.5, quantum=0.75, pilot=control, supply="qwen" if control else "mixed"
)
env = Episode(deck, config, seat=2)
policy = buyer("value_11")
v = env.reset()
while v is not None:
    v = env.step(policy.select(v))
print(env.score)
