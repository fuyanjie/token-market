# Data card

**Unit.** One task counts once irrespective of orders, seeds and methods. The 15-source, eight-domain open pool has 14,400 tasks clustered on 3,600 materials. Only 673 are original upstream questions. The remaining 13,727 are derived tasks. Dependence within materials matters.

| Split | Use | Tasks |
|---|---|---:|
| train | fitting | 8,000 |
| dev | model selection | 1,200 |
| cal | calibration | 800 |
| tn | new material | 2,000 |
| ts | held source | 1,200 |
| to | new combination | 1,200 |

Transfer = tn + ts + to. Of its 4,400 tasks across 1,100 clusters, 186 are original upstream questions. Total = train + dev + cal + transfer. The strict 2,727-task subset appearing in transfer tests overlaps the panel. The 1,100 transfer clusters form 1,098 broader groups. Excluding 76 tasks with broad links to train, dev or cal leaves 4,324. A broad link signals dependence, without establishing label leakage. All have been analyzed previously. Neither the source mix nor the task frequencies represent measured commercial demand.

## Files and verification boundary

- [sources.csv](../data/sources.csv) records source, clusters, tasks, license label, scope note, URL and source fingerprint in that order. Labels document the project inventory. Verify upstream rights separately before redistribution.
- [contracts.csv](../data/contracts.csv) has 30 contracts × eight views including subtotals. Counts include correct, valid, steps, empty and at_cap. Paid and reserve refer to billing. inp and out count tokens. This table contains aggregate records. Task-level derived arrays are distributed in `open/`. The fields `empty` and `at_cap` count tasks with at least one matching step. Each task counts at most once per contract for either field.
- [fixed_service.csv](../data/fixed_service.csv) is the canonical 15-method board. [fixed_seeds.csv](../data/fixed_seeds.csv) gives the 75 underlying seed totals, including actual submissions and peak cash. [fixed_panels.csv](../data/fixed_panels.csv) has 375 rows. Each method-seed has an overall result, three disjoint splits and a 4,324-task sensitivity analysis on the same trajectories. This last view excludes broad links to fitting, development and calibration. It is distinct from the separate 2,727-task transfer analysis.
- [fixed_intervals.csv](../data/fixed_intervals.csv) contains exploratory pointwise 95% intervals for accuracy, fee and paired differences against Solo. We resample material clusters within each evaluation split and pair the same draws of clusters and seeds across methods. [Reproduction](METHODS.en.md) uses the two sets of fitted policy outputs. The aggregate means alone cannot recover the intervals.
- [buyers.csv](../data/buyers.csv) and [reference.csv](../data/reference.csv) retain the 50 original policy–seed rows and the original setting means to support historical refits. The displayed Dynamic uses Econ90. The four controls, three archived adaptations and two proposed buyers contribute 45 seed rows. The six contract-restricted adaptations contribute 30 more. [Fixed-service provenance](../data/fixed_provenance.json) identifies their frozen inputs, settings and output hashes.
- [Development selection](../data/extra_dev_selection.csv), [training budgets](../data/extra_training.csv), [split totals](../data/extra_scores.csv), [initial choices](../data/extra_routes.csv) and [decisions](../data/extra_decisions.csv) describe the additional six. A supervision cell can end in a blocked request or a first-answer fallback. `done` indicates an available final contract result. It does not assess parsing or completeness.
- [economy.csv](../data/economy.csv) holds Solo, the low-cost single-order control and Dynamic from the same 4,400-task panel. The middle row isolates the cost of adding orders and is outside the comparison. The empirical frontier uses only the 15 displayed means. It imposes no new per-task budget and does not imply statistical dominance.
- [learning.csv](../data/learning.csv) contains five seeds plus the mean for each of four training schedules. `new_material_accuracy_pct_IN` is accuracy in percent on 2,000 tasks, with the original training item retained. `vs_mix_pp_IN` subtracts the paired mixed schedule before rounding. These tasks already count toward the 4,400. For the item and material contrasts in the dashboard, the archived probe loss is OUT minus IN. Subtract the same-operation probe from the original for the item effect, and the other-material probe from the same-material, different-operation probe for the material effect.
- [wallet.csv](../data/wallet.csv) is the six-row view of the Dynamic versus Solo market comparison from [market.csv](../data/market.csv). The 5 seed values reconstruct the estimate. The lo and hi columns are archived intervals. [economic.csv](../data/economic.csv) records the separate joint test and exploratory adjustment.
- [primary.csv](../data/primary.csv) and [transfer.csv](../data/transfer.csv) preserve separate historical six- and five-hypothesis families. The script recomputes their Holm corrections separately. The archived hypotheses use their original setting keys. Their test results do not transfer to the 15 displayed rows.
- [provenance.json](../data/provenance.json) identifies upstream aggregates by SHA-256. SHA256SUMS covers distributed files. Verify the ZIP digest independently before use.

**Access.** [Source packs](../materials/README.md#english) contain 10,012 tasks with labels and 430,362 replies. Scripts reconstruct 4,388 additional tasks and labels. Hidden tests, private shop assignments, model weights, full response archives, raw order logs and trained checkpoints are excluded. The synthetic practice catalogue exposes only its own generated roles. No external service is contacted. Software terms are in [LICENSE](../LICENSE). They grant no rights to third-party source materials.

**解读。** 留来源、新材料和新组合用于观察不同形式的泛化。同一材料的多道题、五个种子与多次订单均不能扩充独立样本量。本包提供复验用的派生得分和参数指纹。记忆效应针对控制器，不能解释为底层模型记住原题。

### Reading the figures offline

Run `python3 -I -B examples/check_results.py` in the package directory. Only the Python standard library and aggregate tables are needed. To redraw the wallet figures into a **new** directory, run `python3 -I -B examples/wallet_figure.py --out ../wallet-figures`. The paired intervals are read from the archive. The script checks the data and draws the figure without refitting a buyer or rerunning a market. The `shared` command uses compliant sellers and 12,000 simulated micro-CNY by default. The audited results instead use 7,600, 15,200 or 30,400 per 40 tasks. Fee differences are means per task.

15 种方法都用全部 4,400 题计算，Dynamic 只展示经济设置。费用按每题模拟微元计算，钱包得分按每 40 题全链履约且答对的数量计算。费用筛选使用已记录的均值。记忆实验的 2,000 道新材料题已包含在开放复验中。[中文方法说明](METHODS.md)

## Open research arrays

[Contract, array and billing checks](BENCHMARK.md#english) use `python3 -I -B tm.py validate`. The 30 contracts cover 432,000 task-contract cells, with 43 used role slots and four inactive ones. Multiple contracts can reuse a role. These cells are not independent observations.

context stores pre-purchase vectors, lexical stores sparse public feature counts and usage stores measured input lengths. engine includes group indices, training-only supervision, derived binary service outcomes, step payments, reserves, receipt statistics and within-task response equality classes. The four reserved workflow slots are disabled. Excluded workflows have no score columns. Under the open protocol local file inspection cannot be prevented. Do not access the evaluator directly from a buyer. All arrays are numeric and load with allow_pickle=False. See [methods](RESEARCH.md) and [external validity](VALIDITY.md) for intervention and market data.
