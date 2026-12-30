# Token Market

[File index](docs/FILES.md) · [中文](README.md) · [Evaluation scope](docs/BENCHMARK.md#english) · [Interactive report](results/index.html) · [Data card](docs/DATA.md) · [Buyer API](docs/RESEARCH.md) · [Market evidence](docs/VALIDITY.md) · [Ten-pass refits, invoice oversight and data-only submissions](docs/REPLICATION.md)

**A benchmark for buying LLM inference under a budget.** A buyer must decide which model and provider to use, whether to split a task across orders, and when to stop after a paid response. The buyer sees no reference answer, hidden backend or unpurchased result.

[Quick start](#quick-start) · [Add a buyer](#add-a-buyer) · [Compare methods](#methods-under-fixed-service) · [Shared wallets](#how-six-seats-compete) · [Transfer and memory](#transfer-and-memory) · [Reproduction](#reproduction)

| Scope | Coverage | Explore |
|---|---|---|
| Sellers | 36 shops, 9 models, 108 listings | [Prices](#supply-and-prices) · [Compliance](#dishonest-sellers-and-contract-compliance) |
| Tasks | 14,400 tasks, 3,600 material clusters, 15 sources, 8 domains | [Dataset mix](#dataset-composition) · [Three orders](#trace-three-orders) |
| Buyers | 30 contracts, 15 methods | [Competition](#how-six-seats-compete) · [Transfer and memory](#transfer-and-memory) |

**What can I run offline?** Plug in a buyer, settle purchases over 30 contracts, compare against 15 methods and test competition in a public six-seat market. The package includes features, scores and usage derived from real inference. The download includes 10,012 tasks with answer keys and a subset of model replies. Local reconstruction covers the other 4,388 tasks. Private audited-market assignments remain evaluator-only. The open evaluation tasks have already been analyzed.

## Three contributions

1. **Strategic seller simulator.** Separate model capability from provider compliance. Measure how substitute supply, capacity, price adjustments, incentives and audits affect procurement.
2. **Multi-order tasks and baselines.** Compare planned single calls, repeated sampling, evidence collection, synthesis and review on the same materials. Track how actual predecessors affect downstream deliveries and total cost.
3. **Buyer benchmark.** A buyer may remember which service worked for a particular financial report. Can it choose well on a new report? Our [training-order experiment](#transfer-and-memory) measures item dependence and performance on unseen materials. Separate wallet evaluations track spending and compliance.

> **How much does training order matter for each buyer?** Compared with ten mixed passes, nine chained passes followed by one mixed pass reduced the item effect by 19.24% for Hybrid Solo and 21.11% for Hybrid Dynamic. Accuracy on new materials rose by 0.472 and 0.465 percentage points, respectively. Both buyers spent more on average. The ensemble still had the highest accuracy.

**Why evaluate a sequence?** Dynamic saves 30.18 simulated micro-CNY per task relative to Solo under fixed service. In the six-seat market the saving is 27.50 at the standard wallet and 1.76 at half budget. The interval at half budget crosses zero. A sequence reveals how much spending changes as cash runs low.

## Quick start

On GitHub choose **Code → Download ZIP** and extract the archive. From the folder containing `tm.py`, open `README.html` for the bilingual guide or `results/index.html` for the interactive report. See the [reference environment](requirements.txt) for full Linux refits.

**Explore the results.** Open the [interactive report](results/index.html) or verify the files and aggregate tables with the commands below. Both checks use only the Python standard library and run offline without calling a model.

```bash
python3 -I -B tm.py check
python3 -I -B examples/check_results.py
```

**Evaluate your own buyer.** Start with the development split. For scoring and data checks install NumPy in a virtual environment or use an environment that already has it. Evaluation runs offline without API credentials or a GPU.

```bash
python3 -m pip install numpy
python3 -I -B tm.py validate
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
python3 -I -B tm.py compare --run ../mine --out ../comparison
```

Each row in `../comparison/comparison.csv` gives the run minus one reference mean. Accuracy differences are in percentage points and fees are in simulated micro-CNY per task. `summary.json` records splits, seed, file digests and the count of ambiguous retention scores. This comparison requires the full open panel and a cash cap of 1,000 per task. Differences between a single run and five-seed means are descriptive. An [optional trusted replay](docs/BENCHMARK.md#english) records retention decisions.

On the 4,400 open evaluation tasks, the unmodified example gets **2,018 correct** in 7,016 calls at a mean cost of 329.40 simulated micro-CNY. Replacing the entire example with the two-line D9 buyer gives **1,878 correct**. These are interface checks. See the controlled comparison below for the 15 methods.

**Fair use.** Obtain training supervision through `fit`. Select on `dev` and freeze before using `transfer`. Local users can inspect the archive. Buyers must never read scoring arrays, private tags or unpurchased outcomes. [Access and protocol](docs/BENCHMARK.md#english)

[![Seller quotes, buyer decisions, settlement and wallet scoring](assets/market-overview-en.png)](assets/market-overview-en.png)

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

[![Accuracy and cost for the 15 displayed methods. Six observed Pareto frontier points are green.](assets/cost-en.png)](assets/cost-en.png)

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

Cheaper initial choices lower spending and accuracy. At the same cost preference, allowing multiple orders recovers **3.67 percentage points** at an additional **49.85** per task. This difference includes changes to the initial route and subsequent purchases. The middle row is a diagnostic outside the frontier. [Single-order control](data/economy.csv)

**Where do the savings hold?** Relative to Solo, Dynamic gains 2.59 percentage points on new materials and spends 41.05 less per task. On held-out sources it matches Solo’s accuracy and spends 48.07 less. On unseen combinations it gains 2.83 points and spends 5.82 more. Only the new-material split shows both higher mean accuracy and lower mean spending.

### How six seats compete

In the public shared market, seat 0 runs your buyer. Seats 1, 3 and 5 buy direct answers from Qwen3.5-9B. Seat 2 uses Qwen3.5-27B and seat 4 uses Qwen3-8B. Each seat keeps a separate wallet. A shared seed sets round priority. Once a shop has sold two slots, it may reject further orders in that round. Match opponents, task order, seed and initial budget when comparing buyers.

**How is a wallet scored?** In the archived audited market each correct task earns one point only if every filled order complied. Even if the initial answer was correct, a breached paid review voids the point when discarded or missed by the auditor. Sum over 40 tasks. More openings measure market variation without adding independent materials.

**Public replay and archived research use different conditions.** The public `shared` track defaults to 12,000 micro-CNY per seat with full compliance. The chart uses the archived audited market. Six seats share supply and each handles 40 tasks. The standard wallet is 15,200 micro-CNY per seat. The other budgets are half and twice this amount. All 24 rotations reuse the same tasks.

[![Changes in wallet scores and fees for Dynamic versus Solo. The half-budget fee interval crosses zero.](assets/six-seats-en.png)](assets/six-seats-en.png)

Dynamic minus Solo, with 95% confidence intervals in brackets. Budgets and fees are in simulated micro-CNY. [Open vector chart](assets/wallet-en.svg)

| Budget per seat | Score difference per 40 tasks | Fee difference per task |
| ---: | ---: | ---: |
| 7,600 | +2.77 [+2.37, +3.17] | −1.76 [−5.26, +1.73] |
| 15,200 | +0.86 [+0.41, +1.31] | −27.50 [−32.33, −22.72] |
| 30,400 | +0.86 [+0.41, +1.31] | −27.50 [−32.33, −22.72] |

At standard budget, Dynamic gains 0.86 qualified answers per 40 tasks and saves 27.50 micro-CNY per task relative to Solo. At half budget, it gains 2.77 and saves 1.76, with a 95% interval of −5.26 to +1.73 for the fee difference. The standard-budget joint test of quality, spending and safeguards including compliance gives p ≈ 0.058 after adjustment for four exploratory comparisons. This misses the 0.05 threshold. The six contract-restricted adaptations were evaluated under fixed service only. [Paired intervals](data/wallet.csv) · [Joint test](data/economic.csv) · [Plot script](examples/wallet_figure.py)

### Transfer and memory

#### Ten passes with domain groups

**Does weaker dependence on individual items help buyers choose more accurately on new materials?** Here all three schedules group by domain. Static mixing takes five tasks from each of eight domains per batch. Chained training runs ten consecutive batches per domain before switching. The 9 + 1 schedule shares the first nine passes with the pure chain and mixes domains in the final pass. All three use 3,200 training slots and 800 updates.

[![Standalone predictor after ten passes of static mixing, pure domain chains or nine chained passes and a final mixed pass.](assets/predictor-order-en.png)](assets/predictor-order-en.png)

**Memory on the left, generalization on the right.** We replace a matched training example with the original item in the same slot. From the reduction in prediction error on that item, we subtract the improvement on another question using the same material and operation. A smaller effect indicates less dependence on the original item. The right panel shows accuracy when the predictor selects contracts by quality on 2,000 in-domain tasks from new materials. The pure chain has the smallest item effect. The 9 + 1 schedule has the highest mean accuracy.

The standalone predictor chooses among 30 contracts by predicted quality alone. The 9 + 1 schedule gained 0.841 percentage points over the pure chain and 0.203 over static mixing. The latter difference did not survive multiplicity correction. [Seed results](data/predictor_order.csv) · [Paired tests](data/predictor_contrasts.csv)

#### Solo and Dynamic across 18 configurations

**Does weaker dependence on individual items improve procurement on new materials?** We tested three pre-purchase quality predictors under all three schedules for each buyer. Solo can place at most one order from 13 contracts. Dynamic has 30 contracts and can follow up after a paid response. Each task has a cap of 1,000 simulated micro-CNY. We score the answer the buyer adopts.

- **Neural** predicts contract quality directly with a neural network.
- **Hybrid** estimates average quality by contract and response format on other materials. A neural network learns how far the current task departs from that average.
- **Ensemble** retains the original buyer. Only its neural components change schedule. Trees, text models and other components stay fixed.

[![Relative to static mixing, 9 + 1 reduced the item effect in all six comparisons. Both Hybrid buyers gained accuracy. Ensemble accuracy changed little.](assets/buyer-order-en.png)](assets/buyer-order-en.png)

**Which architecture benefited?** For Hybrid Solo and Dynamic, 9 + 1 reduced the item effect by **19.24% and 21.11%** and raised accuracy on new in-domain materials by **0.472 and 0.465 percentage points**, respectively. Accuracy rose for all five seeds in each buyer. All four tests survived Holm correction. Neural Solo also passed both tests. Neural Dynamic’s accuracy gain did not survive correction. Neither buyer showed a significant difference between the Hybrid and Neural gains after correction. We cannot conclude that the prior amplified the schedule effect.

**Which architecture achieved the highest accuracy?** Ensemble led within each buyer, although accuracy changed little across schedules. Relative to static mixing, 9 + 1 changed the selected contract on 40.87% and 44.71% of tasks for Hybrid Solo and Dynamic, versus 4.73% and 3.56% for Ensemble. Hybrid buyers spent an extra 7.61 and 1.38 simulated micro-CNY per task. The two schedules shared the same cap but differed in actual spending.

<details><summary>All 18 results · item dependence, accuracy and cost</summary>

Accuracy and mean cost cover the 2,000 in-domain tasks from new materials within the 4,400-task open evaluation above. A separate intervention estimates item dependence. Compare memory within each architecture and buyer because prediction scales and historical information differ.

| Buyer | Architecture | Domain schedule | Item effect ↓ | Accuracy ↑ | Mean cost ↓ |
|---|---|---|---:|---:|---:|
| Solo | Neural | 10 mixed | 0.024207 | 57.385% | 235.56 |
| Solo | Neural | 10 chained | 0.018076 | 56.922% | 234.48 |
| Solo | Neural | 9 chained + 1 mixed | 0.019058 | 57.707% | 240.82 |
| Solo | Hybrid | 10 mixed | 0.025800 | 57.207% | 232.91 |
| Solo | Hybrid | 10 chained | 0.020127 | 57.114% | 236.48 |
| Solo | Hybrid | 9 chained + 1 mixed | 0.020835 | 57.679% | 240.53 |
| Solo | Ensemble | 10 mixed | 0.002052 | 60.069% | 253.44 |
| Solo | Ensemble | 10 chained | 0.001670 | 60.042% | 253.61 |
| Solo | Ensemble | 9 chained + 1 mixed | 0.001675 | 60.068% | 253.39 |
| Dynamic | Neural | 10 mixed | 0.031342 | 59.406% | 200.15 |
| Dynamic | Neural | 10 chained | 0.023364 | 58.541% | 198.21 |
| Dynamic | Neural | 9 chained + 1 mixed | 0.024313 | 59.640% | 201.70 |
| Dynamic | Hybrid | 10 mixed | 0.034265 | 59.271% | 202.58 |
| Dynamic | Hybrid | 10 chained | 0.026752 | 58.755% | 201.50 |
| Dynamic | Hybrid | 9 chained + 1 mixed | 0.027032 | 59.736% | 203.96 |
| Dynamic | Ensemble | 10 mixed | 0.002667 | 62.589% | 211.06 |
| Dynamic | Ensemble | 10 chained | 0.002138 | 62.595% | 211.80 |
| Dynamic | Ensemble | 9 chained + 1 mixed | 0.002215 | 62.583% | 210.94 |

</details>

<details><summary>Inference and reproduction</summary>

Each intervention keeps 3,199 shared training slots and swaps the original item for a matched alternative at the same position. Hybrid uses five-fold cross-fitting by material cluster on the shared data, excluding both swapped items. Solo and Dynamic share quality predictions within Neural and within Hybrid. Each buyer retains its cost estimates, authorization rules and post-purchase decisions. We reused the six archived Ensemble runs. This study did not rerun the six-seat market.

The 800 swaps share 400 material blocks. The 2,000 in-domain tasks cover 500 material clusters. We used five paired seeds and 10,000 paired bootstrap draws. Bars show unadjusted 95% intervals. The standalone predictor retains the 124-test correction from the training-length study. For buyers, we applied Holm correction separately to 24 primary tests and 12 architecture interactions. These previously analyzed open materials cannot establish that weaker item dependence caused better generalization or that template dependence disappeared.

[Means and transfer panels](data/buyer_order_means.csv) · [Per-seed results](data/buyer_order_seeds.csv) · [Paired tests](data/buyer_order_tests.csv) · [Interactions](data/buyer_order_interaction.csv) · [Script](examples/buyer_order.py)

M, C and T denote static mixing, the pure chain and 9 + 1. This command checks means and contrasts against seed records and redraws the buyer chart with archived intervals. Estimating the intervals again requires item-level records.

```bash
python3 -I -B examples/buyer_order.py --out ../buyer-figures
```

</details>

### Reproduction

**Buyer refits across 18 settings.** Neural, Hybrid and Ensemble each serve Solo and Dynamic under three schedules. They use ten mixed passes, ten domain-chained passes or nine chained passes followed by one mixed pass. Each implementation covers 800 interventions and five paired seeds, yielding 72,000 rows. Across settings, CPU mean accuracy on the 4,400 evaluation tasks differs from the published table by at most 0.0080 percentage points. Four-device mean accuracy agrees to floating-point precision. [Refit commands](refit/README.md) · [Paired values](refit/comparison.csv)

**Tasks, answers and replies.** The download includes 10,012 tasks from 12 sources and 430,362 visible replies. Local scripts reconstruct 4,388 tasks and labels from TabMWP, SciQ and SciFact. Upstream files cannot recreate historical replies. Labels, source identities and unpurchased replies are evaluator-only. [Data and reconstruction](materials/README.md#english) · [Source terms](materials/rights.csv) · [Coverage and digests](materials/manifest.csv)

```sh
python3 -I -B refit/check.py
python3 -I -B materials/restore.py --public-only --out ../coverage
python3 -I -B materials/verify.py
```

For aggregate verification, use the first two [quick start](#quick-start) commands. After installation, `python3 -I -B -m unittest discover -v` runs the regression suite. The command below runs the public refit and replay pipeline on Linux. Use the [reference environment](requirements.txt) for refits with NumPy and SciPy.

```bash
python3 -m pip install -r requirements.txt
python3 -I -B tm.py all --workers 5 --out ../token-market-run
```

Allow 4 GB of disk and 16 GB of RAM. The pipeline refits fixed-service policies, runs the public market and reconciles archived audited markets. It checks records for 48,000 eight-pass fits and refits 48 of them by default. The ten-pass comparison of 18 buyer settings uses archived seed tables. `all` does not refit those settings or regenerate model outputs. [Scope by command](docs/BENCHMARK.md#english)

To rerun just the six contract-restricted adaptations, use a fresh output directory. The command fits lightweight buyers, selects among three settings per method on development data and checks orders, refunds and scores against the existing service records.

```bash
python3 -I -B tm.py train-six --workers 4 --out ../six
```

[Six-method protocol](extensions/protocol.json) · [Development selection](data/extra_dev_selection.csv) · [Calls and adoption](data/extra_decisions.csv) · [Reproduction notes](docs/METHODS.en.md) · [Provenance and hashes](data/fixed_provenance.json)

| Command | Purpose |
|---|---|
| `check` / `validate` | Check file integrity, aggregate scores, task arrays, contracts, group splits and intervention isolation |
| `compare` | Reconcile fixed-service bills and scores and report differences from the 15 reference means |
| `real` | Fixed-service feature evaluation with bills and split scores |
| `shared` / `thin` | Six-seat market under original or reduced supply |
| `train` | Refit archived buyers at frozen settings. The display keeps one setting per method. Use `train-six` for the six restricted policies |
| `memory --pairs 800 --seeds 5` | Refit all eight-pass memory interventions. Compute intensive |
| `audit-market` | Reconcile 56 market settings, external comparisons and memory effects |
| `reproduce` / `mix` / `evaluate` | [Additional commands](docs/PROTOCOL.md) for report generation with a sample run, fixed mixtures and synthetic practice |

### Citation and use

[Input fingerprints](data/provenance.json) · [Reproduction limits](docs/KDD.md). Cite Token Market with the SHA-256 digest of `SHA256SUMS`, panel, budget and menu.

The [software license](LICENSE) covers the code. Check separate usage terms for datasets, models and figures. See the [upstream inventory](data/sources.csv).
