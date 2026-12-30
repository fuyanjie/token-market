# Additional commands · 辅助评测协议

[中文入口](../README.md) · [English](../README.en.md)

## Aggregate replay

Use `reproduce` for arithmetic replay of the [15 displayed methods](METHODS.en.md). Within each of seeds 77135–77139, divide correct answers, payments, bills and submissions by all 4,400 arrivals. Then average the five seed means. A missing submission earns zero. A blocked follow-up can leave an earlier paid answer intact. Payments are simulated micro-CNY. The percentage-point contrast equals 100 × the difference in accuracy from Solo. Only the cost-sensitive setting of Dynamic is displayed. Historical input files preserve their original method identifiers for reconciliation. `train` refits the archived runs and `train-six` fits the six additional restricted adaptations.

`mix` accepts a JSON object with nonnegative probabilities summing to one. Letters name workflows, digits name model slots. D is direct, P/H planned, K repeated, Y/G extraction then synthesis, F/J parallel then fusion and V review. See [supported keys](../data/contracts.csv). Unlisted paths are unavailable. Missing coverage does not count as failed purchases.

For each split with N tasks and contract totals C, the portfolio mean is Σ w[a] C[a] / N. This is exact for task-independent randomization under recorded fixed service. It does not enforce a per-task cap or sequential wallet. D9 and G88 reconcile to Direct and Fixed. Do not select weights on transfer results and present those scores as held out.

## External buyer · 只用合成题调试

Copy [buyer.py](../examples/buyer.py) outside the archive. Implement one synchronous function. For example, take the cheapest affordable hold on wave one.

```python
from decimal import Decimal

def choose(view):
    if view["wave"] == 2 or not view["offers"]:
        return None
    offer = min(view["offers"], key=lambda x: Decimal(x["hold"]))
    return [offer["shop"], offer["model"], "answer"]
```

- Inputs are round (1–40), wave, remaining including this round, balance, task, first, offers and actions. Monetary amounts are decimal strings. The task contains op and values. No label, future event or unpurchased response enters the view.
- First is null or a receipt with shop, model, kind, value, visible and paid. Offers give model and shop identifiers, rates, availability and the required hold. Use only listed pairs. Return None to stop or abstain. Invalid actions abort the run.
- Choose answer → optional review or notes → merge. An unfilled first order ends the round. Only a filled first order enables a successor. Notes alone cannot score. The last nonempty final response wins. A failed review can leave the first answer in place.
- Seat 0 faces five fixed buyers targeting M8/M9/M8/M5/M8. Each wave clears a simultaneous snapshot with seeded priority and two slots per shop. Each seat starts with the same budget. Compare policies with identical seed, budget and stress flag. Start a new process to reset buyer state.
- Hold at the posted rates for 128 + 8 × list length + prior visible tokens and 160 output tokens. Rejections cost zero. Filled orders settle even when unusable. Release hold minus payment. UG@40 counts correct tasks where every filled order honored its contract. Practice logs include all 240 seat-round outcomes after play.
- Generated operations are sum, range and sum of even values. [demo.py](../demo.py) specifies illustrative accuracy and length draws. Neither the replies nor the seller identities are empirical. The 108 listings preserve per-model price distributions with regenerated shop associations. Optional `--stress` applies a seeded 35% draw to eligible deviations, including substitution, changed caps and excess billing. This is a sensitivity setting with no estimated industry prevalence.

Python plug-ins execute with the permissions of the caller. The API isolates ordinary inputs only. Never run untrusted buyers here or submit practice scores as Token Market results.
