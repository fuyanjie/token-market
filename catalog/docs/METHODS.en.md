# Buyer methods and limits

[Project](../README.en.md) · [中文](METHODS.md) · [Interactive report](../results/index.html) · [Main table](../data/fixed_service.csv)

**This study compares executable fixed-service policies.** We show one setting per method. Four controls, three literature adaptations, Solo and Dynamic use archived predictions. We fitted lightweight buyers for the six contract-restricted adaptations on the original split and checked their purchases against the same cached services. The nine research baselines describe the restricted implementations below. Their original services, training corpora and complete workflows were unavailable here.

## Common protocol

- **Data.** The splits reserve 8,000 tasks for fitting, 1,200 for development and 800 for calibration. The six restricted policies skip calibration. Open evaluation has 2,000 new-material, 1,200 held-source and 1,200 new-combination tasks from 1,100 core material groups. Only 186 of these are original upstream questions. Rules produced the other 4,214. The evaluator reuses frozen contract grades without independently regrading the underlying answers. The materials have been studied previously.
- **Information.** Before purchase, a buyer observes public task features, offers and available funds. The six restricted policies use at most 321 features including 267 base features, 40 public statistics, log length and 13 format indicators. Fitting data determine scaling. The first payment unlocks a receipt. Pre-purchase inputs exclude task IDs, hidden source labels, outcomes, realized outputs and future charges.
- **Accounting.** Each task starts with 1,000 simulated micro-CNY. Each step reserves its limit, charges its usage and releases the excess immediately. Split workflows, reviews and paid answer selection all count. A task without a submitted contract result scores zero. A blocked follow-up can leave a paid first answer intact. Submission alone cannot guarantee a nonempty, parseable or correct response.
- **Denominator.** We average over all 4,400 arrivals per seed and then over five paired seeds. Controller CPU time is separate from service charges. The historical runs and six restricted policies differ in supervision, menus and tuning opportunities. All three differences can affect the results.

## Nine buyer policies

| Method | Decision | Coverage or limit |
|---|---|---|
| Direct | Always buy D9 | A direct answer from M9 |
| Plan | Always buy H5 | A plan and an answer from M5 within a single call |
| Fixed | Always buy G88 | M8 extracts and then synthesizes in two paid calls |
| Repeat | Always buy K88 | M8 samples twice and selects or revises in a third paid call |
| Cascade Routing | Estimate quality, price and error correlations, then decide whether to buy again and which result to keep | [Dekoninck et al., ICML 2025](https://proceedings.mlr.press/v267/dekoninck25a.html). At most two single answers, fee weight 0.05 |
| MasRouter | Choose a coordination pattern, roles and models hierarchically, then deploy deterministically | [Yue et al., ACL 2025](https://aclanthology.org/2025.acl-long.757/). Finite workflow tree, shuffled training, fee weight 0.025 |
| CARL | Estimate the conditional gain over a direct answer from logged actions and randomized probes, with a conservative fallback | [Wei et al., EMNLP 2026](https://aclanthology.org/2026.emnlp-main.2214/). Only D9 and G88, 15% random probe mixture, propensity adjustment and calibration |
| Solo | Stack grouped out-of-fold predictions of quality and price to choose a single contract | At most one order under the cash gate |
| Dynamic (Ours) | Use a cost-sensitive initial choice, consider a split, and allow review or retention after purchase | The display uses the archived `Econ90` setting, with shrinkage predictors and fee weight 0.4 on both sides |

[Archived settings](../open/spec.json) · [Archived buyer refit](../retrain/score.py) · [Decisions and settlement](../retrain/decide.py)

## Six restricted literature adaptations

After training and development checks, each method chose from three predefined settings. The criterion was five-seed mean development accuracy minus `0.10 × mean fee / 1000`. Lower fees broke ties, followed by grid order. All choices were frozen before evaluating the full open panel once. Supervision counts below refer to one fit.

| Method | Implemented decision | Missing native capability or restriction |
|---|---|---|
| BEST-Route | Estimate the probability of matching or beating D9 for nine direct actions and K88. Choose the cheapest predicted bill meeting 0.95. Ties include two wrong answers | [Ding et al., ICML 2025](https://proceedings.mlr.press/v267/ding25d.html). Only M8 can sample twice, followed by paid selection or revision. The original reward model and general sample counts are unavailable. K88 was never selected |
| CAP | Fix M8. Sort D8, V88, G88 and J888 by mean training cost. Classify the first successful protocol or abstain. Inverse regularization C is 0.25 | [Yang et al., Findings of EMNLP 2026](https://aclanthology.org/2026.findings-emnlp.1275/). CAP is our shorthand for cost-aware protocol routing. Cached flows stand in for plan-execute-review and broadcast. Abstention reduces coverage |
| UniScale | Shared LinUCB over 21 same-model contracts. Observe only the selected training action. Exploration coefficient 1. Reward weights correctness at 90% and a log fee discount at 10% | [Huang et al., ICML 2026](https://proceedings.mlr.press/v306/huang26bd.html). Workflows proxy inference effort. Search and a verifier are absent. The additive linear mean on concatenated context and action features lacks interaction terms. No evaluation updates |
| Select-Then-Decompose | Start with D8, P8, H8, Y88, G88, F888 or J888. Development selected zero fee penalty. For the first three, paid receipt confidence below 0.70 allows one switch. Keep the more confident answer | [Liu et al., EMNLP 2025](https://aclanthology.org/2025.emnlp-main.278/). Fitted selector and validator. D8 may switch to P8 or H8, and P8 or H8 to D9. Explicit workflows terminate. The original prompting, free-form decomposition and repeated verification are unavailable |
| CLEAR | Fit a shifted-surge curve on D8, P8 and H8 with caps of 96, 224 and 352. Solve for a shadow price on the training distribution. The target is 1.15 times predicted D8 spending. Zero allocation is allowed | [Wan et al., ICML 2026](https://proceedings.mlr.press/v306/wan26p.html). Prompts change along with caps. No future query list or online global allocation. All five H8 attempts per seed were blocked |
| PILOT | Form a nine-arm prior on 1,600 tasks from 400 disjoint training groups. Update arm-specific LinUCB from 6,400 selected-only responses. Exploration coefficient 1. Use frozen mean rewards and predicted holds at evaluation | [Panda et al., 2025](https://arxiv.org/abs/2508.21141). No human preference prior, cross-task knapsack or evaluation updates |

**Supervision and delivery counts differ.** BEST-Route, CAP, Select-Then-Decompose and CLEAR use 80,000, 32,000, 64,000 and 24,000 task–contract cells per fit. These include denials scoring zero and first-answer fallbacks. CLEAR records 16,003 paid steps. The Select-Then-Decompose validator uses 24,003 paid training receipts from D8, P8, H8 and D9. UniScale gets 8,000 chosen outcomes. PILOT gets 14,400 prior cells and 6,400 chosen outcomes. Training charges count accessed contract steps. Shared prefixes can recur. All underlying calls came from the cache.

**Observed decisions.** These counts cover 22,000 task–seed observations for each buyer. Each task appears five times.

- Select-Then-Decompose requested 3,005 switches and paid for 1,109. It kept the first answer 762 times and adopted the second 347 times. Of these changes, 24 fixed an error and 11 spoiled a correct answer. Another 1,896 blocked switches left the first answer intact. There were 75 observations with no submission.
- UniScale chose G88 in 21,926 observations. The result largely reflects a fixed split. BEST-Route never sampled twice, so these runs cannot establish the value of repeated sampling.
- Per seed, CAP abstained on 1,895 tasks and missed one more submission. CLEAR abstained on 462 and lost another five at authorization. BEST-Route, CAP and CLEAR produced identical models and evaluation records across seeds. Select-Then-Decompose fitted the same model and varied the random switch stream.

[Grid and access rules](../extensions/protocol.json) · [Decisions](../extensions/policies.py) · [Selection](../data/extra_dev_selection.csv) · [Supervision and cost](../data/extra_training.csv) · [Initial routes](../data/extra_routes.csv) · [Paid follow-ups](../data/extra_decisions.csv)

## Pareto frontiers and uncertainty

The frontier covers mean fee and accuracy for the 15 displayed points. Adding the omitted archived quality setting would remove MasRouter from the frontier. [Archive keys](../data/reference.csv) remain for reproducing previous studies. Requiring a submission for every task leaves BEST-Route, Direct, PILOT and Dynamic on this frontier. The fee filter changes which means are displayed. It does not enforce a new per-task cap or reopen a market.

We checked tasks, correct answers, submissions, charges and peak holds for each split. Within the three splits we resampled 500, 300 and 300 material clusters with replacement and crossed them with resampled paired seeds. Each of 10,000 draws used the same clusters and seeds for all methods. The intervals use the 2.5th and 97.5th percentiles. Contrasts against Solo use differences within a draw. The intervals are exploratory and pointwise. They do not establish simultaneous wins or a ranking of native methods.

A broader linkage filter removes 76 tasks associated with fitting, development or calibration, leaving 4,324 tasks. All split and sensitivity results filter the recorded full-panel trajectories. Replaying only a subset could change random switches because they use a shared stream. The primary denominator remains 4,400 tasks.

[Per-seed results](../data/fixed_panels.csv) · [Intervals](../data/fixed_intervals.csv) · [Computation](../examples/fixed_intervals.py) · [Data card](DATA.md)

## Offline reproduction

Run these commands in the complete release directory on Linux with the [reference environment](../requirements.txt). The first two commands need only the standard library. A matching archived refit can replace `../base`.

```bash
python3 -I -B tm.py check
python3 -I -B examples/check_results.py
python3 -I -B tm.py train-six --workers 4 --out ../six
python3 -I -B tm.py train --workers 4 --out ../base
python3 -I -B examples/fixed_intervals.py --base ../base --six ../six --out ../paired
```

Use fresh directories. `train-six` checks settings, split summaries and settlement. `train` preserves historical settings for reconciliation. Numerical libraries may change borderline choices and the scripts report deviations. This supplement adds fixed-service measurements only.
