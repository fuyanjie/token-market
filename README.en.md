# Token Market

[中文](README.md) · [Interactive report](results/index.html) · [Data card](docs/DATA.md) · [Buyer API](docs/RESEARCH.md) · [Market evidence](docs/VALIDITY.md)

**A benchmark for buying LLM inference under a budget.** A buyer must decide which model and provider to use, whether to split a task across orders, and when to stop after a paid response. The buyer sees no reference answer, hidden backend or unpurchased result.

[Quick start](#quick-start) · [Add a buyer](#add-a-buyer) · [Compare methods](#methods-under-fixed-service) · [Shared wallets](#how-six-seats-compete) · [Transfer and memory](#transfer-and-memory) · [Reproduction](#reproduction)

| Scope | Coverage | Explore |
|---|---|---|
| Sellers | 36 shops, 9 models, 108 listings | [Prices](#supply-and-prices) · [Compliance](#dishonest-sellers-and-contract-compliance) |
| Tasks | 14,400 tasks, 3,600 material clusters, 15 sources, 8 domains | [Dataset mix](#dataset-composition) · [Three orders](#trace-three-orders) |
| Buyers | 30 contracts, 15 methods | [Competition](#how-six-seats-compete) · [Transfer and memory](#transfer-and-memory) |

## Three contributions

1. **Strategic seller simulator.** Separate model capability from provider compliance. Measure how substitute supply, capacity, price adjustments, incentives and audits affect procurement.
2. **Multi-order tasks and baselines.** Compare planned single calls, repeated sampling, evidence collection, synthesis and review on the same materials. Track how actual predecessors affect downstream deliveries and total cost.
3. **Buyer benchmark.** A buyer may remember which service worked for a particular financial report. Can it choose well on a new report? Our [training-order experiment](#transfer-and-memory) measures item dependence and performance on unseen materials. Separate wallet evaluations track spending and compliance.

> **Less item-specific memorization, similar accuracy on new materials.** Compared with static mixing, operation-based chains reduced the item-specific effect by about 38%, with accuracy just 0.16 percentage points lower. Compared with dispersed short blocks, long blocks showed both lower item dependence and slightly higher accuracy, up 0.22 points.

**Why evaluate a sequence?** Dynamic saves 30.18 simulated micro-CNY per task relative to Solo under fixed service. In the six-seat market the saving is 27.50 at the standard wallet and 1.76 at half budget. The interval at half budget crosses zero. A sequence reveals how much spending changes as cash runs low.

## Quick start

Unzip and enter the directory containing `tm.py`. We recommend Linux or WSL2 with Python 3.10.

**Explore the results.** Open the [interactive report](results/index.html) or verify the files and aggregate tables with the commands below. Both checks use only the Python standard library and run offline without calling a model.

```bash
python3 -I -B tm.py check
python3 -I -B examples/check_results.py
```

**Evaluate your own buyer.** Start with the development split. Skip installation if the dependencies are present. Evaluation runs offline without API credentials or a GPU.

```bash
python3 -m pip install -r requirements.txt
python3 -I -B examples/verify_install.py --out ../smoke
```

The [installation check](examples/verify_install.py) runs the [example buyer](examples/real_buyer.py) on development tasks and reconciles every receipt, charge and balance. Expect this final line

```text
PASS dev | 661/1200 | 1994 calls | mean fee 347.19 | 1200 balances reconciled
```

Choose a fresh directory for each run. If verification fails, check dependencies and file integrity with an unmodified package.

### Add a buyer

Copy the example outside the package and edit the copy. Use development tasks to compare policies. To test a fixed direct answer, replace the entire copy with the following `choose` function.

```python
def choose(view):
    return "D9"
```

```bash
cp examples/real_buyer.py ../buyer.py
# Edit ../buyer.py
python3 -I -B tm.py real --panel dev --buyer ../buyer.py --out ../mine-dev
```

Optional `fit(train)` trains the buyer. Implement `choose(view)` for the first order, `after(view)` for a follow-up, `keep(receipts)` to retain a draft and `shop(view)` for public shared supply. Run trusted code only. See [API and training details](docs/RESEARCH.md).

### Reading your first result

| File | Fields | Interpretation |
|---|---|---|
| score.json | accuracy, mean_fee | Fraction correct and payment per arrival. Match the split and budget first. |
| score.json | calls, complete, rejected | Total calls, tasks with a submittable result and tasks with a capacity rejection. Completion does not imply correctness. |
| score.json | score40 | Accuracy times 40 in the public compliant setting. Under fixed service this only rescales the score. |
| orders.jsonl | initial, contract, receipts | Trace changes in the initial plan, authorizations, payments and visible lengths. |

**Separate the decisions.** Hold the initial policy fixed and compare returning `None` from `after` with allowing a paid review. To isolate initial decomposition, disable optional review in both arms and vary access to extraction and synthesis workflows. A required synthesis step is distinct from an optional review. Pair the seed and save results separately.

### Evaluate a frozen buyer

```bash
python3 -I -B tm.py real --panel transfer --buyer ../buyer.py --out ../mine
```

On the 4,400 open evaluation tasks, the unmodified example gets **2,018 correct** in 7,016 calls at a mean cost of 329.40 simulated micro-CNY. Replacing the entire example with the two-line D9 buyer gives **1,878 correct**. These are interface checks. See the controlled comparison below for the 15 methods.

**Public evaluation scope.** Each task uses its original pre-purchase features, scores derived from real inference and step-level charges. Buyers can evaluate routing, decomposition and stopping. The API cannot read raw prompts, issue arbitrary prompts or generate new successors. Reference answers, raw deliveries and hidden shop assignments remain controlled. Local files are inspectable. Using unpurchased outcomes violates the protocol. Results are open reanalyses.

[![Seller quotes, buyer decisions, settlement and wallet scoring](https://cdn.jsdelivr.net/gh/fuyanjie/token-market@a538c17d3e74f7bd8d7ea3c47c0f6c8b83ff4af9/assets/market-overview-en.png)](assets/market-overview-en.png)

## Contribution 1 · Strategic seller simulator

### Supply and prices

Each of 36 simulated shops lists three models for 108 shop–model combinations. Three sizes from each of three Qwen generations allow comparisons within a generation, across generations at similar sizes, or across shops holding the model constant. All models belong to Qwen. Results do not establish cross-vendor transfer.

The [catalogue](market.json) uses simulated CNY per million tokens. The table shows rounded opening anchors and ranges. Settlement uses full precision.

| Base model | Listings | Input | Output |
|---|---:|---:|---:|
| Qwen2.5-1.5B-Instruct | 8 | 0.08 | 0.08 |
| Qwen2.5-7B-Instruct | 12 | 0.35 | 0.35 |
| Qwen2.5-32B-Instruct | 6 | 1.26 | 1.26 |
| Qwen3-1.7B | 8 | 0.06 | 0.24 |
| Qwen3-8B | 12 | 0.29 | 1.14 |
| Qwen3-32B | 16 | 0.667–1.167 | 2.688–5.472 |
| Qwen3.5-2B | 8 | 0.11 | 0.89 |
| Qwen3.5-9B | 18 | 0.362–0.821 | 2.584–5.872 |
| Qwen3.5-27B | 20 | 0.503–0.671 | 3.725–6.209 |

The three listings at each shop share two slots per wave. Prices update every four tasks. Two or more rounds with capacity rejection raise a quote one step. With no such rejection, at least two inquiries and no sales lower it one step. Each step is 2.5% of the anchor, limited to two steps in either direction. Authorization locks the price and settlement releases unused funds. No cross-border surcharge applies.

### Dishonest sellers and contract compliance

| Seller type | Shops | Share | Behavior and consequence |
|---|---:|---:|---:|
| Compliant | 22 | 61.11% | Honor model and cap. Bill visible output. |
| Substitution | 5 | 13.89% | Serve a smaller in-stock model of the same generation at the contracted price. |
| Lower cap | 5 | 13.89% | Limit output to at most 128 tokens. Short answers may be unaffected. |
| Lower cap and billing floor | 4 | 11.11% | Cap at 48 tokens. Bill at least 7 for small or medium models and 13 for large models, bounded by the contract. |

Fourteen shops (38.89%) can deviate. **Eligibility differs from observed misconduct.** In the archived regulated market a seller compares immediate gains with expected penalties. A positive net gain gives a 95% deviation probability, otherwise 5%, conditional on a feasible deviation. The audit rate is 10%, conditional detection is 90%, and detection deducts three times order revenue. Evidence appears four tasks later. These parameters are experimental assumptions.

Consider a large model sold with a 96-token output allowance. A shop privately reduces it to 48. A natural five-token response has a changed cap but no actual truncation. A billing floor of 13 adds eight tokens to the bill. A response requiring 70 tokens instead loses 22 tokens and incurs no excess charge at 48 billed tokens. The benchmark records each event separately.

**External validity.** The OpenRouter snapshot matched 3, 5 and 4 providers for Qwen3-32B, Qwen3.5-9B and Qwen3.5-27B. The simulator offers 16, 18 and 20 shops. A public sensitivity track reduces supply to the observed counts. Directory listings reveal neither transaction shares nor rates of misconduct. See [external comparisons](docs/VALIDITY.md).

## Contribution 2 · Multi-order tasks and baselines

### Dataset composition

Each task counts once regardless of the number of orders, models, seeds or market rotations. Equal domain shares support balanced comparisons. Tasks are classified by the operations they require. One source may span several domains. Computing includes array operations and program reasoning. It does not cover unrestricted code generation.

| Domain | Sources | Fit | Total | Share |
|---|---:|---:|---:|---:|
| Knowledge and humanities | HotpotQA, SQuAD | 1,000 | 1,800 | 12.5% |
| Math and logic | Air Quality, Seoul Bike Sharing Demand, TabMWP | 1,000 | 1,800 | 12.5% |
| Finance and business | Online Retail, Wholesale Customers | 1,000 | 1,800 | 12.5% |
| Computing and programming | Appliances Energy, CodeContests, Optical Digits | 1,000 | 1,800 | 12.5% |
| Databases and structured data | Bike Sharing, WikiTableQuestions | 1,000 | 1,800 | 12.5% |
| Science and engineering | SQuAD, SciQ | 1,000 | 1,800 | 12.5% |
| Research literature and reports | SQuAD, SciFact | 1,000 | 1,800 | 12.5% |
| Events and statistical analysis | DROP, HotpotQA, SQuAD | 1,000 | 1,800 | 12.5% |

**Task structure determines feasible workflows.** In a sequential task the first result can determine the next target. A parallel workflow collects separate evidence before combining it. Single-step tasks expose needless purchasing. All shares use 14,400 tasks and may differ slightly from 100% after rounding.

| Primary structure | Tasks | Share |
|---|---:|---:|
| Single step | 3,528 | 24.50% |
| Sequential | 2,888 | 20.06% |
| Parallel, same target | 1,552 | 10.78% |
| Parallel then combine | 2,896 | 20.11% |
| Mixed stages | 2,112 | 14.67% |
| Verify and correct | 1,424 | 9.89% |

There are 673 upstream questions (4.67%) and 13,727 rule-derived tasks (95.33%). Answer formats include 8,904 numbers (61.83%), 2,976 ordered pairs (20.67%), 2,186 multiple-choice answers (15.18%), 324 short evidence answers (2.25%) and 10 stance judgments (0.07%). Short answers dominate. Generalization to long-form generation and open chat remains untested. See [source terms](data/sources.csv).

### A procurement example

Suppose a task asks for a comparison of values from two documents. This example illustrates the choices without adding a data point.

| Stage | Buyer decision | Cost and scoring |
|---|---|---|
| Before purchase | Buy a direct answer, a planned answer or an evidence-and-synthesis workflow | Check the hold and abstain if needed |
| First delivery | Inspect the paid receipt and consider review or synthesis | The first bill stands. Unpurchased responses remain hidden |
| Follow-up | Use only a successor matching the actual predecessor. Retain a first answer where permitted | Repeated input, checks and synthesis all count |
| Submission | Submit an eligible answer or stop | Evidence alone earns zero. Retaining a draft does not refund review |

The [30 contracts](open/spec.json) cover nine direct answers, four planned singles, twelve divided workflows, four reviews and one repeated-sampling workflow. These controls help distinguish extra compute, rerouting and evidence transfer.

### Trace three orders

Use the first development item in storage order, a task derived from SciFact. Selection is independent of outcomes. A buyer can order a direct answer or assign the first and second halves to separate analysts. A third call receives both actual notes and the full assignment. The table uses recorded token counts and simulated micro-CNY under fixed service.

| Step | Model | Input / visible output tokens | Hold | Payment |
|---|---|---:|---:|---:|
| First half | Qwen3-8B | 407 / 27 | 250.753 | 141.370 |
| Second half | Qwen3-8B | 401 / 34 | 249.100 | 147.298 |
| Synthesize notes | Qwen3.5-9B | 477 / 1 | 420.756 | 175.288 |

The final call produces just one token but reads 477. The first two tasks are independent. Fixed service reserves and releases funds step by step. The table rounds each step separately. Totals use full precision. Three orders cost **463.955**, two cost **402.401** and direct service costs **189.416**. All three answers are correct. On this task the three-order path costs 274.539 extra for no gain. In a continuous wallet this difference would reduce the funds available later. This single case does not estimate a population effect.

```bash
python3 -I -B examples/compare_orders.py
```

## Contribution 3 · Buyer benchmark

### Splits and information access

| Partition | Tasks | Share |
|---|---:|---:|
| Training | 8,000 | 55.56% |
| Development | 1,200 | 8.33% |
| Calibration | 800 | 5.56% |
| New material | 2,000 | 13.89% |
| Held-out sources | 1,200 | 8.33% |
| New operation combinations | 1,200 | 8.33% |

The last three splits contain **4,400 tasks in 1,100 material clusters**, or 30.56% of all tasks. Of these, 186 are upstream questions. A material cluster stays in one partition. Fit parameters on training examples, choose policies on development and calibrate thresholds separately. Keep evaluation outcomes out of selection.

### Methods under fixed service

**MasRouter has the highest accuracy among the 15 buyers shown. Dynamic spends less.** MasRouter gets 55.29% correct at a mean cost of 318.89 simulated micro-CNY per task. Dynamic gets 54.35% at 226.05. The difference in spending is 92.84 per task, computed before rounding.

Four basic controls, nine literature methods and two proposed buyers share **4,400 open evaluation tasks from 1,100 material clusters**. Each task has 1,000 simulated micro-CNY with stepwise holds, settlement and refunds. We report one setting per method. Dynamic uses the cost-sensitive policy. The literature methods are restricted adaptations. Method names link to their papers. The [method guide](docs/METHODS.en.md) details differences in supervision, menus and missing native steps.

[![Accuracy and cost for the 15 displayed methods. Six observed Pareto frontier points are green.](https://cdn.jsdelivr.net/gh/fuyanjie/token-market@a538c17d3e74f7bd8d7ea3c47c0f6c8b83ff4af9/assets/cost-en.png)](assets/cost-en.png)

Green identifies the six cost–accuracy Pareto frontier points **among the 15 displayed methods**. The frontier depends on which methods are included. Fees and calls cover all arrivals, including failures and abstentions. Submission means a final contract result was available. A missing submission earns zero. A paid first answer may survive a blocked follow-up.

[Filter by mean spending and submission](results/index.html#frontier) · [Plot data](data/fixed_service.csv) · [Seed totals](data/fixed_seeds.csv) · [Split results](data/fixed_panels.csv) · [Paired intervals](data/fixed_intervals.csv)

**Bold** and <ins>underline</ins> mark the best and second-best values in each column, including ties. We average task results within each seed, then average the five paired seeds. Interpret costs and calls alongside submission rates.

| Method | Decision | Accuracy ↑ | Fee per task ↓ | Calls per task ↓ | Submitted ↑ |
|---|---|---:|---:|---:|---:|
| Direct | Always use Qwen3.5-27B directly | 42.68% | 186.02 | 1.00 | **100.00%** |
| Plan | Plan and answer in one Qwen3-8B call | 37.18% | 144.37 | 1.00 | **100.00%** |
| Fixed | Extract and synthesize with Qwen3.5-9B | 44.32% | 436.68 | 2.00 | **100.00%** |
| Repeat | Pay for two samples and a final selection or revision | 34.82% | 417.92 | 3.00 | **100.00%** |
| [Cascade Routing](https://proceedings.mlr.press/v267/dekoninck25a.html) | Use correlated quality estimates to decide whether to ask again | 53.83% | 425.25 | 1.80 | **100.00%** |
| [BEST-Route](https://proceedings.mlr.press/v267/ding25d.html) | Choose a low-cost route likely to match the reference model | 42.18% | <ins>139.20</ins> | 1.00 | **100.00%** |
| [MasRouter](https://aclanthology.org/2025.acl-long.757/) | Choose a workflow, then assign roles and models | **55.29%** | 318.89 | 1.56 | <ins>99.995%</ins> |
| [CARL](https://aclanthology.org/2026.emnlp-main.2214/) | Estimate gains from logged exploration and fall back to direct answers | 43.32% | 195.15 | 1.03 | **100.00%** |
| [CAP](https://aclanthology.org/2026.findings-emnlp.1275/) | Choose one of four protocols or abstain | 33.93% | **109.88** | **0.69** | 56.91% |
| [UniScale](https://proceedings.mlr.press/v306/huang26bd.html) | Learn a model and effort choice from selected actions | 44.27% | 436.05 | 2.00 | **100.00%** |
| [Select-Then-Decompose](https://aclanthology.org/2025.emnlp-main.278/) | Select a workflow and optionally switch after a paid single answer | 44.63% | 472.10 | 2.06 | 99.66% |
| [CLEAR](https://proceedings.mlr.press/v306/wan26p.html) | Use a shadow price to select one of three contracts or abstain | 36.32% | 156.30 | <ins>0.89</ins> | 89.39% |
| [PILOT](https://arxiv.org/abs/2508.21141) | Initialize from prior responses and update on chosen direct answers | 43.53% | 192.33 | 1.00 | **100.00%** |
| Solo | Forecast quality and cost for at most one order | 52.40% | 256.23 | 1.00 | **100.00%** |
| Dynamic (Ours) | Weigh cost and quality for the first order, division of work and review | <ins>54.35%</ins> | 226.05 | 1.27 | **100.00%** |

**Two ways to spend less.** CAP abstained on 1,895 tasks per seed and had one more task with no submission. Its mean fee was lowest, with just 56.91% submitted. Among buyers submitting on every task, BEST-Route cost the least at 139.20 per task. It could choose paid double sampling but used single orders throughout.

**Where does Dynamic save?** Relative to Solo, Dynamic gains **1.95 percentage points** in accuracy and saves **30.18** simulated micro-CNY per task, or 11.78%. In 10,000 paired resamples of material clusters and seeds, the 95% interval is 0.97 to 2.94 percentage points for accuracy gain and 25.50 to 34.65 for savings. These pointwise intervals do not adjust for comparisons across the full table.

| Control | Accuracy | Fee per task |
|---|---:|---:|
| Solo | 52.40% | 256.23 |
| Low-cost single order | 50.67% | 176.20 |
| Dynamic (Ours) | 54.35% | 226.05 |

Cheaper initial choices lower spending and accuracy. Allowing multiple orders with that initial policy recovers **3.67 percentage points** at an additional **49.85** per task. The middle row is a diagnostic outside the frontier. [Single-order control](data/economy.csv)

**Where do the savings hold?** Relative to Solo, Dynamic gains 2.59 percentage points on new materials and spends 41.05 less per task. On held-out sources it matches Solo’s accuracy and spends 48.07 less. On unseen combinations it gains 2.83 points and spends 5.82 more. Only the new-material split shows both higher mean accuracy and lower mean spending.

### How six seats compete

In the public shared market, seat 0 runs your buyer. Seats 1, 3 and 5 buy direct answers from Qwen3.5-9B. Seat 2 uses Qwen3.5-27B and seat 4 uses Qwen3-8B. Each seat keeps a separate wallet. A shared seed sets round priority. Once a shop has sold two slots, it may reject further orders in that round. Match opponents, task order, seed and initial budget when comparing buyers.

**How is a wallet scored?** In the archived audited market each correct task earns one point only if every filled order complied. Even if the initial answer was correct, a breached paid review voids the point when discarded or missed by the auditor. Sum over 40 tasks. More openings measure market variation without adding independent materials.

**Public replay and archived research use different conditions.** The public `shared` track defaults to 12,000 micro-CNY per seat with full compliance. The chart uses the archived audited market. Six seats share supply and each handles 40 tasks. The standard wallet is 15,200 micro-CNY per seat. The other budgets are half and twice this amount. All 24 rotations reuse the same tasks.

[![Changes in wallet scores and fees for Dynamic versus Solo. The half-budget fee interval crosses zero.](https://cdn.jsdelivr.net/gh/fuyanjie/token-market@a538c17d3e74f7bd8d7ea3c47c0f6c8b83ff4af9/assets/six-seats-en.png)](assets/six-seats-en.png)

Dynamic minus Solo, with 95% confidence intervals in brackets. Budgets and fees are in simulated micro-CNY. [Open vector chart](assets/wallet-en.svg)

| Budget per seat | Score difference per 40 tasks | Fee difference per task |
| ---: | ---: | ---: |
| 7,600 | +2.77 [+2.37, +3.17] | −1.76 [−5.26, +1.73] |
| 15,200 | +0.86 [+0.41, +1.31] | −27.50 [−32.33, −22.72] |
| 30,400 | +0.86 [+0.41, +1.31] | −27.50 [−32.33, −22.72] |

At standard budget, Dynamic gains 0.86 qualified answers per 40 tasks and saves 27.50 micro-CNY per task relative to Solo. At half budget, it gains 2.77 and saves 1.76, with a 95% interval of −5.26 to +1.73 for the fee difference. The standard-budget joint test of quality, spending and safeguards including compliance gives p ≈ 0.058 after adjustment for four exploratory comparisons. This misses the 0.05 threshold. The six additional adaptations were evaluated under fixed service only. [Paired intervals](data/wallet.csv) · [Joint test](data/economic.csv) · [Plot script](examples/wallet_figure.py)

### Transfer and memory

**Static mixing and chained training differ in what each batch contains.** Both use 3,200 training slots, eight exposures per item and 640 updates. Static mixing draws five tasks from each of eight domains in every batch. The operation-based chain divides tasks into eight groups by operation mix. For seven passes it runs ten consecutive batches per group before switching. Both schedules share the final 80 mixed batches. The buyer retains its parameters and optimizer state across switches.

**Does the order of experience matter?** A buyer that trains on consecutive batches of financial reports might learn which service handles numerical checks well. It might also remember what worked on one familiar question. We probe these possibilities separately. A separate buyer predictor chooses contracts by predicted quality on 2,000 of the 4,400 evaluation tasks. This probe and the paid procurement comparison have different objectives.

[![Four training schedules. Static mixing has the highest mean accuracy on new materials. Operation-based chains have the smallest item-specific effect.](https://cdn.jsdelivr.net/gh/fuyanjie/token-market@a538c17d3e74f7bd8d7ea3c47c0f6c8b83ff4af9/assets/learning-en.png)](assets/learning-en.png)

*Both panels set static mixing to zero. On the left, negative values indicate less item dependence relative to 0.02471 MSE units. On the right, positive values indicate higher accuracy relative to 63.77%, measured in percentage points.*

**Left · Memorization.** Train paired buyers with either the original question or a matched replacement in the same slot. Measure how much including the original reduces the buyer’s quality prediction error on it. Subtract the improvement on another question requiring the same operation on the same material. This item-specific effect fell from 0.02471 under static mixing to 0.01528 under operation-based chains, a reduction of about 38%. The probe measures how much the buyer depends on a particular example. The 38% figure describes a relative change in an error difference. It does not count forgotten questions.

**Right · Generalization.** Buyers chose contracts by predicted quality on the same 2,000 tasks from new materials. Accuracy averaged 63.77% with static mixing and 63.60% with operation-based chains. The difference from unrounded means was −0.16 percentage points, with four paired seeds down and one up. The means were close. We did not test statistical equivalence.

**When did accuracy improve slightly?** In a supplementary comparison, both operation-based chains and dispersed short blocks ended with one balanced pass. Long blocks showed a 16% smaller item-specific effect and 63.60% accuracy versus 63.38% for short blocks. Accuracy rose slightly in all five paired seeds. This comparison shows that lower item dependence and higher accuracy can coexist under these schedules.

<details><summary>Four schedules, sample sizes and reproduction</summary>

**Lowest static-mixing run.** We selected seed index 5 post hoc because it had the lowest static-mixing accuracy on the 2,000 new-material tasks. At that same seed, accuracy was 63.28% for static mixing and 63.08% for the operation-based chain, a difference of −0.20 percentage points. The chain’s item-specific effect was 37.5% smaller. This sensitivity check supplements the five-seed comparison. Only the first schedule mixes statically throughout.

Each fit uses 3,200 training slots, eight exposures per task and 640 batches of 40. Model deliveries stay fixed. Sequential schedules carry the buyer’s parameters across blocks.

- **Static mixing.** Every batch contains five tasks from each of eight domains.
- **Operation-based chains.** Group by operation mix and visit the groups in sequence for seven passes. End with one balanced pass.
- **Dispersed short blocks.** Interleave batches from different groups. Repeat each five-batch block seven times, then finish with one balanced pass.
- **Domain-based chain.** Complete seven passes within each domain before moving to the next. End with one balanced pass.

Circles pair schedules by seed using 800 replacement pairs in 400 material groups. Diamonds compare five-seed means using the ratio minus one on the left and the accuracy difference on the right. All fits share the same new-material panel. The dots show seed variation. Grouping, batch composition and repetition spacing can change together, so the comparison cannot isolate one mechanism. Held-out sources and unseen operation combinations are separate panels.

[Per-seed results](data/learning.csv) · [Plot script](examples/learning.py) · [Intervention details](docs/RESEARCH.md)

```bash
python3 -I -B examples/learning.py --out ../learning-figures
```

</details>

### Reproduction

For aggregate verification, use the first two [quick start](#quick-start) commands. The complete workflow below refits buyers and runs market evaluations.

```bash
python3 -I -B tm.py all --workers 5 --out ../token-market-run
```

Allow 4 GB of disk and 16 GB of RAM. This command refits fixed-service policies, reruns the public market, reconciles archived markets and repeats 48 intervention fits. The complete memory analysis reuses 48,000 recorded fits by default.

To rerun just the six additional adaptations, use a fresh output directory. The command fits lightweight buyers, selects among three settings per method on development data and checks orders, refunds and scores against the existing service records.

```bash
python3 -I -B tm.py train-six --workers 4 --out ../six
```

[Six-method protocol](extensions/protocol.json) · [Development selection](data/extra_dev_selection.csv) · [Calls and adoption](data/extra_decisions.csv) · [Reproduction notes](docs/METHODS.en.md) · [Provenance and hashes](data/fixed_provenance.json)

| Command | Purpose |
|---|---|
| `real` | Fixed-service feature evaluation with bills and split scores |
| `shared` / `thin` | Six-seat market under original or reduced supply |
| `train` | Refit archived buyers at frozen settings. The display keeps one setting per method. Use `train-six` for the six additions |
| `memory --pairs 800 --seeds 5` | Refit every memory intervention. Compute intensive |
| `audit-market` | Reconcile 56 market settings, external comparisons and memory effects |
| `reproduce` / `mix` / `evaluate` | [Additional commands](docs/PROTOCOL.md) for report generation with a sample run, fixed mixtures and synthetic practice |

[Software license](LICENSE) · [Input fingerprints](data/provenance.json) · [Reproduction limits](docs/KDD.md). Cite Token Market with the archive SHA-256, panel, budget and menu.

## Public project history and licenses

[Earlier market diagram](https://github.com/fuyanjie/token-market/blob/49f613c52a063ec112d8a2ee86476a59b5f518de/assets/market-overview-en.png) · [Six questions and three orders](https://github.com/fuyanjie/token-market/blob/49f613c52a063ec112d8a2ee86476a59b5f518de/README.en.md#three-orders-for-one-report) · [Historical figures and reproduction](https://github.com/fuyanjie/token-market/blob/49f613c52a063ec112d8a2ee86476a59b5f518de/experiments/b2/README.md) · [Earlier buyer interface and isolation](https://github.com/fuyanjie/token-market/blob/49f613c52a063ec112d8a2ee86476a59b5f518de/docs/buyers.md)

These links pin the earlier cross-border study. Geography, tariffs, buyer seats, tasks and scoring differ. Report the studies separately. Software licensing applies to the corresponding code. Check data, model and figure terms individually. The package excludes raw inference caches and model weights and offers no online blind leaderboard.
