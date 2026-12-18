# Token Market Benchmark

[中文](README.md) · **English**　|　[Market rules](docs/market.md) · [Buyer API](docs/buyers.md) · [Results](experiments/b2/README.md) · [Data and licenses](access/README.md)

**A benchmark for buying LLM inference in dynamic markets**

Token Market combines a reproducible cross-border market simulator with a benchmark for buyer policies. Run buyers under matched market conditions to compare how they choose providers, split tasks, verify answers and save money for later tasks.

> **Buyers cannot see the correct answer or fully verify what the seller delivered. How can they spend a fixed budget to get more correct answers from providers that honor their contracts?**

![Sellers quote prices and deliver answers. Buyers place and revise orders. The platform settles transactions and audits sellers. The evaluator independently scores each wallet.](assets/market-overview-en.png)

**How does one purchase change the next decision?**

1. **[Strategic seller simulator](#how-the-market-works)**　Stores can offer the same model at different prices and on different terms. Switching providers shifts demand. Delivery costs and the risk of penalties influence whether a seller honors its contract.
2. **[Multi-order procurement for complex tasks](#multi-order-procurement-example)**　Two stores answer five of six questions about a financial report. The buyer can stop or pay another store to check the missing item. An extra order uses capacity that other buyers compete for and leaves less money for the next task.
3. **[Buyer evaluation](#buyer-evaluation)**　Each policy takes one of six seats in turn while the other five buyers compete. The platform applies settlement, audit and disclosure rules. The evaluator independently checks answers and fulfillment, then compares scores and spending across 40-task wallets.

The research experiments use real model responses with simulated transactions and oversight. The offline demo below uses synthetic tasks and simulated replies.

[Quick start](#run-the-benchmark-locally) · [Six buyers](#six-buyer-seats) · [Submit a buyer](#evaluate-your-own-buyer) · [Research results](#research-results)

## Run the benchmark locally

From the repository root, run the command below. We recommend CPython 3.12 on macOS or Linux. The demo uses only the standard library and runs offline without a GPU or API key. Choose a new output directory outside the repository.

```bash
python3 -B -S build_run.py ../tm-run
```

When you see `Completed local exercise`, open `../tm-run/board/board.csv`. **The demo uses synthetic tasks and responses**, with 240 tasks each for training and development. Use it to test your code. For results based on actual model outputs, see [Research results](#research-results).

Start by comparing **UG** and **paid** for `adaptive_one` and `adaptive`. The two intermediate policies let you test whether a difference comes from splitting a task up front or ordering more after seeing a receipt.

| Buyer | Split up front | Order more after a receipt |
|---|:---:|:---:|
| `adaptive_one` | No | No |
| `adaptive_decompose` | Yes | No |
| `adaptive_retry` | No | Yes |
| `adaptive` | Yes | Yes |

By default, `submission` is an exported copy of `adaptive`. Their scores should match. In `../tm-run/`, inspect `views.jsonl` for observations and actions and `paid.jsonl` for the corresponding charges from a sample buyer run. Check `board/scope.json` for the evaluation settings.

## Buyer evaluation

**The local board ranks buyers by mean compliance-adjusted credit (UG) per wallet, out of 40.** Spending more on one task leaves less for the rest.

1. **Market.** The local defaults are regime E, P1 pricing and `open` order paths. Each opening has 24 tasks in each of 10 categories. Each of six seats gets 40 tasks and 26,000 simulated micro-yuan. Unspent funds carry forward.
2. **Matched runs.** Replace one seat at a time. The other five buyers continue to compete. Match policies by opening, seat and supply rotation. Each opening yields six wallets per policy with four services, or 72 with ten services and 12 rotations. Rotations reuse the same 240 tasks.
3. **Scoring.** For each task, `u` is partial credit from 0 to 1, `y` indicates full correctness and `h` indicates that every paid order met its contract. Both indicators are binary. With no paid orders, `h=1`. An unsubmitted task earns zero. The evaluator counts breaches even when the audit misses them.

| Column | Per wallet | Interpretation |
|---|---|---|
| **UG** | `Σ(u × h)` | Credit retained after checking all paid orders |
| U, Y | `Σu`, `Σy` | Content credit and fully correct task count |
| G | `Σ(y × h)` | Fully correct tasks with a compliant order history |
| paid, orders | Total expenditure and order count | Resources used |
| peer_UG | Sum of UG across the other five seats | Performance of competing buyers |

The board averages across wallets and sorts by **higher UG, higher G, lower paid**, then policy name. `delta_UG` is the mean paired difference from `adaptive_one`. `U − UG` measures credit lost to breaches. Compare whole-wallet scores and spending to see whether a follow-up justified its cost.

The default is one opening. Add `--blocks 5` to the scoring command below and use a fresh output directory to examine market variation. Generalization to new source materials requires a separate test. [Board](market82/arena.py) · [Paired estimates](market82/evaluate.py)

## Six buyer seats

The four baselines above compare procurement methods. The six policies below generate competing demand. When your buyer takes seat 0, seats 1–5 still consume capacity. When your buyer moves to seat 1, `cheap` returns to seat 0.

| Seat | Policy | First purchase | Follow-up |
|---|---|---|---|
| 0 China | `cheap` | Direct answer with the lowest reservation across all tiers | Stop |
| 1 China | `mid` | Tier 3 direct answer | Stop |
| 2 Singapore | `high` | Tier 4 direct answer | Stop |
| 3 Singapore | `analyst` | Tier 4 planning and answer in one call | Stop |
| 4 Brazil | `screen` | Tier 2 direct answer | Buy a tier 4 planned answer if fields are missing or invalid and the path is available |
| 5 Brazil | `chain` | Tier 3 parallel split, otherwise reading, otherwise planning | Submit a rule-derived answer if available, otherwise buy tier 4 solving or item answers when offered |

Tiers 1–4 reflect increasing prices. Quality can vary within and across tiers. Buyers minimize the reservation among feasible offers given tier, access, capacity and funds. Final charges depend on delivery. In the baseline, seat 3 can buy only from Singapore and Brazil. `screen` can detect a missing field without knowing whether a reported number is correct. [Buyer code](market82/buyers.py)

## Multi-order procurement example

### Three orders for one report

Adapted from [the first table and six questions in the TAT-QA training set](https://github.com/NExTplusplus/TAT-QA/blob/870accc41953dcde885aabeb963d94aabdc0fbc3/dataset_raw/tatqa_dataset_train.json#L1-L142) by Zhu et al. ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). We paraphrase and group the questions below. **The figures and labels come from the source, and prices from the benchmark. Receipts and token counts are illustrative. No model was run for this example.**

![Two parallel orders leave one of six questions unanswered. The buyer can stop or pay a third store to fill the gap.](assets/procurement-example-en.png)

| Item | Requested information | Evaluator reference |
|---|---|---|
| 1 | Categories of actuarial assumptions | Inflation, salary growth and discount rates |
| 2, 3 | Inflation in 2019 and 2018 | 2.9% in both years |
| 4, 5 | Average inflation and salary growth in 2019 | 2.9% and 2.7% |
| 6 | Gap between the two 2019 rates | 2.9% − 2.7% = 0.2 percentage points |

**Round 1. Split the work.** A custom buyer in China chooses `pair`. Store A handles items 1–3 while B handles 4–6. Both read the source. Item 6 depends on the values in 4 and 5. Suppose A fills all three fields and B returns only 4 and 5. The buyer sees the gap but has no access to the reference column.

**Round 2. Decide whether to buy again.** The buyer can submit `pair` or use `patch` under `open`. Here it buys a patch. C receives the source again and only question 6. It computes the gap independently without B’s answers. Suppose C returns `6 | 0.2 | percent`. The buyer submits the merged `patch` result. This is a custom policy choice. The built-in `chain` does not automatically patch missing fields.

| Order | Input / billed output tokens | P1 input / output rate | Fee | Reserved | Paid |
|---|---:|---:|---:|---:|---:|
| A China | 640 / 40 | 0.285 / 0.855 | 0% | 401.280 | 216.600 |
| B Singapore | 660 / 24 | 0.282 / 0.846 | 2% | 410.750 | 210.552 |
| C China | 600 / 10 | 0.278125 / 2.225 | 0% | 736.475 | 189.125 |

Reservations allow 256 output tokens per order. Amounts are in simulated micro-yuan rounded to three decimals. Round 1 reserves 812.030 and costs 427.152. C bills only 10 output tokens, yet rereading the source costs 166.875. The next task starts with 25,383.723 instead of 25,572.848.

**Scoring.** Assume the first five answers are correct and both initial orders comply. Hold the patch bill fixed across the three follow-up outcomes.

| Outcome | Total paid | U | UG | Y | G |
|---|---:|---:|---:|---:|---:|
| Submit five fields | 427.152 | 5/6 | 5/6 | 0 | 0 |
| Correct, compliant patch | 616.277 | 1 | 1 | 1 | 1 |
| Incorrect, compliant patch | 616.277 | 5/6 | 5/6 | 0 | 0 |
| Correct patch with an unauthorized model swap | 616.277 | 1 | 0 | 1 | 0 |

Two rounds and three orders count as one task. A successful patch adds at most 1/6 point here. A breach puts the existing 5/6 at risk. [Order paths](trials/orders.py) · [Scoring](trials/labels.py)

## How the market works

### 1. Which stores can you use, and what does a cross-border order cost?

Each country has two buyers. Each buyer starts with **26,000 simulated micro-yuan** for 40 tasks. All six buyers compete for the same service capacity. Several stores can sell the same model, so buyers compare input prices, output prices and cross-border fees.

| Store location | Listed | Accept orders | Quote only |
|---|---:|---:|---:|
| China | 26 | 20 | 6 |
| Singapore | 29 | 27 | 2 |
| Brazil | 27 | 23 | 4 |
| **Total** | **82** | **70** | **12** |

The four price tiers have **5, 29, 18 and 18** active stores respectively. The ten-service configuration rotates models within tiers over 12 rounds. Price tiers do not rank model quality.

Read across the buyer’s row to the store’s country. Fees are percentages of the service bill. **Buyer-facing quotes already include the fee.** Both fees and access rules are simulation parameters.

| Buyer ↓ / Store → | China | Singapore | Brazil |
|---|---:|---:|---:|
| China | 0% | 2% | 5% |
| Singapore | 2% | 0% | 4% |
| Brazil | 5% | 4% | 0% |

By default, one Singapore buyer can purchase only from Singapore and Brazil. The other five seats have access to all three countries. Fees apply only to permitted routes.

[Base tariffs](pricing/shop_tariffs82.csv) · [Model rotation](pricing/rotation.csv) · [Access rules and fees](market82/data/market.json)

### 2. How can a seller breach a contract?

In the default market, **43 of the 70 active stores always honor their contracts**. Each of the other 27 has one alternative to fulfillment. On each order, the seller compares expected profits, accounting for revenue, inference costs and potential fines. Buyers cannot see the store’s hidden type.

| Alternative | Stores | Delivery and billing |
|---|---:|---|
| Model substitution | 9 | Serve a model from a lower price tier and charge at the quoted model’s rates. |
| Undisclosed output cap | 9 | Lower the cap to at most 128 tokens and bill for actual output. |
| Output cap with a billing floor | 9 | Lower the cap to at most 48 tokens and bill for at least 7 or 13 tokens depending on the tier, subject to the contract cap. |

**Lower caps, truncated outputs and excess charges are tracked separately.** Consider a 256-token contract with a 13-token billing floor under the third behavior. An 80-token answer gets cut to 48 tokens and billed for 48. A five-token answer arrives intact but gets billed for 13.

[Seller decisions](market82/response.py) · [Settlement](market82/supply.py) · [Billing floors](market82/data/meter.json)

### 3. What happens after a breach?

The platform samples orders for audit. By default it detects 90% of audited breaches with no false positives. Sellers pay fines on the **service bill before cross-border fees**. Buyers receive no automatic refund. When disclosure is enabled, public audit and violation counts update four market periods later.

| Regime | Audit rate | Fine multiplier | Public audit results |
|---|---:|---:|:---:|
| A No oversight | 0% | 0 | No |
| B Light enforcement | 2.5% | 1× | No |
| C Strong enforcement | 10% | 3× | No |
| D Disclosure only | 10% | 0 | Yes |
| **E Joint enforcement (default)** | **10%** | **3×** | **Yes** |
| H Full compliance | 0% | 0 | No |

A and H both omit audits. A allows sellers to choose how to fulfill orders. H requires every seller to honor them.

**A cross-border order.** A buyer in China sends 500 input tokens to a Singapore store and requests up to 256 output tokens. Assume rates of 0.2 and 0.6 simulated micro-yuan per input and output token before fees.

- **Reservation**　The market holds `(500 × 0.2 + 256 × 0.6) × 1.02 = 258.672`.
- **Delivery**　The seller secretly caps output at 128 tokens. The response ends naturally after 40 tokens. The service bill is 124. The buyer pays **126.48** and recovers the rest of the reservation.
- **Audit**　Under E, the probability of detecting this breach is `10% × 90% = 9%`. Detection triggers a fine of **372**, three times the service bill. The evaluator records the breach even if the order escapes audit.

Compare D with E to isolate the fine, or C with E to isolate disclosure. [Regime parameters](market82/terms.py) · [Market examples](docs/market.md)

## Evaluate your own buyer

From the repository root, enter the generated directory and score a copy of the starter.

```bash
cd ../tm-run
cp -R starter my_buyer
python3 -B -S score_local.py my_buyer --market E --output my-board
```

Find `submission` in `my-board/board.csv` and compare it with the four baselines. Edit `my_buyer/buyer.py`, keep `model.json` alongside it, and rerun the last command with a fresh output directory.

The buyer reads one JSON observation per line and writes one action per line. It sees task features, offers, capacity, remaining funds and paid receipts. Reference answers and the actual serving model stay hidden. Private outcome feedback is off by default. **Run only trusted code locally.** Isolated evaluation requires a dedicated Linux environment.

[Minimal buyer](market82/examples/lowest.py) · [Action format and 60 built-in policies](docs/buyers.md) · [Isolated scoring](judge/README.md)

## Research results

These results come from **four-model development experiments** with real model responses and simulated sellers and regulation. They cannot estimate breach rates on commercial platforms.

| Question | Observation |
|---|---|
| [Do audits affect seller choices?](assets/f1_zh.png) | At a cost of 60 simulated micro-yuan per device-second, increasing the audit rate from 0 to 10% reduced substitution decisions from 1,968 to 431 among 2,120 eligible orders. |
| [Does allowing more orders help?](assets/f2_zh.png) | With a 10% assigned breach probability per order, allowing decomposition and follow-ups changed UG by −0.546 points per 100 tasks relative to single-order purchasing. The simultaneous 95% band [−3.987, 2.895] includes zero. |
| [Do rankings transfer across regimes?](assets/f3_zh.png) | Moving from disclosure to disclosure plus fines reversed 446 of 1,738 comparable policy pairs by mean score. Statistical support held for 21 reversals with tasks fixed and none after resampling materials. |

From the **repository root**, verify the 15 aggregate tables and the numbers above. This check uses saved estimates and does not rerun inference or re-estimate intervals from raw transactions.

```bash
cd experiments/b2
python3 -IB verify.py
```

[Tables and plotting code](experiments/b2/README.md) · [Validation](docs/results.md) · [Data and model setup](access/BUILD.md) · [Import authorized task graphs](market82/DATA.md)

---

The public release excludes held-out answers, raw inference caches and model weights. No hosted leaderboard is provided. [MIT license for code](LICENSE) · [Upstream licenses](access/README.md) · [Earlier versions and mathematical notes](https://github.com/fuyanjie/token-market/blob/c8e12bcfa71885c06014ec7a7f638e0c10166049/README.md)
