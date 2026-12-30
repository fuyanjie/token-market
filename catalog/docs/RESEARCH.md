# Research tracks · 真实买家接口

The benchmark uses a finite procurement graph, measured service outcomes and policy refits. It does not provide a generative LLM endpoint. For refits use Linux on x86-64 with the [reference environment](../requirements.txt). See [what each command verifies](BENCHMARK.md#english). A preconfigured environment can remain offline. For an offline install use pip with --no-index --find-links pointing to a trusted local wheel directory.

## Implement a buyer

Start with [real_buyer.py](../examples/real_buyer.py). Use only the supplied callback views. The following standalone buyer always chooses the registered direct comparator.

```python
def choose(view):
    return "D9"
```

Expect 1,878 correct on transfer at 1,000 micro-CNY. The buyer can define an optional training callback and four synchronous decision callbacks. Only choose is required. Each file is loaded once per evaluation. One price unit is one millionth of a simulated CNY.

1. Optional fit(train) receives only 8,000 fitting rows. x has 267 dimensions (30 log counts, 13 format slots, 128 hashed question and 96 material features). extra contains 40 public phrase and structure measures. fmt is a format index, g a training group, size a length proxy. y is a 30-column correctness matrix. Divide paid and reserve by scale for micro-CNY. They have up to three ordered entries per contract. Unused slots are zero. Use the given menu order.
2. choose(view) sees x, extra, format, size, menu, remaining and balance. Return one exact contract key or None to abstain. The evaluator handles checkout. See [the full menu](../open/spec.json) and the [workflow glossary](PROTOCOL.md).
3. Optional after(view) runs after an initial direct or planned delivery. Inspect receipt.role, hold, paid, visible and 18 post-purchase features. Return a member of legal with the identical initial role, the initial contract to stop, or None. On fixed service an independent second single from independent is allowed. No change of evidence parent is permitted. Optional keep(receipts) returns True to keep the first final answer. A retained answer still incurs all purchased charges.
4. Optional shop(view) on shared and thin returns a shop from offers, each containing shop and hold. Default selection minimizes the hold with deterministic tie breaking. The requested role fixes the model. There is no hidden seller field.

The planned extraction and fusion paths execute their registered steps on measured predecessors. An unfinished evidence-only path scores zero. An unaffordable follow-up preserves an already purchased direct answer. Output counts include every arrival. Payments in orders.jsonl are integer billionths of a micro-CNY at the task level and decimal micro-CNY strings within receipts. For an untrusted submission run a separate secured evaluator. Python callbacks and offline files do not enforce adversarial isolation.

## Refit and reconcile

The [buyer guide](METHODS.en.md) and [中文方法说明](METHODS.md) describe each comparator, paper links, supported actions, training feedback and unimplemented native steps. The 15-row comparison reuses nine archived policies and evaluates six restricted literature adaptations. Only the cost-sensitive Dynamic appears in the comparison.

1. `tm.py train` uses the historically selected settings, refits the original predictors and checks every archived seed total to a tolerance of 1e-5. The archival files retain additional operating points for compatibility. Review `tables/deviations.json` and `run.json`.
2. `tm.py train-six` fits the six restricted policies and freezes a single development-selected setting for each method across all five seeds. It calls the original fixed-service settlement code and independently reconstructs the resulting order records. A final [check](../examples/check_six.py) compares the refit against the distributed tables. Machine-dependent timings and file digests are excluded from the cross-machine numerical comparison.
3. `tm.py all` includes both fits and a [paired summary](../examples/fixed_intervals.py). It also runs the public practice, research and archival checks described in the README. The six contract-restricted policies only have fixed-service measurements.

Do not inspect evaluation labels to tune a buyer. Numerical differences between BLAS libraries or solvers can change decisions at the boundary. The [frozen protocol](../extensions/protocol.json) lists candidate settings and feedback restrictions. Only training examples are supplied to the fitting logic. The bandit simulations receive the selected action’s outcome after each order. PILOT also has a disjoint prior set.

## Generalization and memorization

Use tn, ts and to separately. Keep questions sharing a material together. The eight-pass intervention experiment below uses a separate neural controller. For the ten-pass buyer comparison use [the seed tables](../data/buyer_order_seeds.csv) and [their checker](../examples/buyer_order.py). Four schedules (mixed, grouped long blocks, dispersed short blocks, mixed tail) compare a mixed baseline, two spacing and grouping treatments and a mixed tail. Each fit uses 3,200 positions, eight exposures and 640 steps. OUT replaces the original with a matched task. IN restores the original. The third arm masks G88 supervision for that item. All arms share background-only standardization. For each probe take OUT minus IN prediction MSE. Item dependence subtracts the same-material, same-operation probe. Material dependence subtracts a different-material match from the same-material different-operation probe. The test panel for score changes contains 2,000 new-material tasks.

`audit-market` reads cached probe losses from all 800 pairs in 400 groups × 5 seeds × 4 schedules × 3 arms. `memory` refits 2 pairs × 2 seeds by default. Use --pairs 800 --seeds 5 for an expensive full refit. Verify the 60-bit parameter signature prefixes. Changes to BLAS or hardware may cause numerical drift. A fingerprint mismatch is reported even when the task scores coincide. Never treat fits as independent tasks.
