# External validity · 市场代表性

**Observed supply is narrower.** The [directory snapshot](../open/directory.json) was retrieved on 2026-12-24 UTC. Match by model ID, keep status 0 and count unique provider names separately from endpoints. The public model list matched only M6, M8 and M9. Other models remain uncalibrated. Multiple endpoints, regions and quantizations need not be substitutes.

| Model | TM shops | Providers / endpoints | Median output/input, TM vs directory | High/low bill, TM vs directory |
|---|---:|---:|---:|---:|
| [Qwen3 32B](https://openrouter.ai/api/v1/models/qwen/qwen3-32b/endpoints) | 16 | 3 / 5 | 4.00 vs 3.50 | 1.85 vs 2.30 |
| [Qwen3.5 9B](https://openrouter.ai/api/v1/models/qwen/qwen3.5-9b/endpoints) | 18 | 5 / 9 | 7.30 vs 1.50 | 2.27 vs 4.00 |
| [Qwen3.5 27B](https://openrouter.ai/api/v1/models/qwen/qwen3.5-27b/endpoints) | 20 | 4 / 6 | 8.00 vs 9.18 | 1.49 vs 2.25 |

Bills use 1,024 uncached input and 128 output tokens. The audit also prices measured transfer lengths. Compare dimensionless ratios. Absolute directory amounts use USD while the simulator uses CNY. No currency conversion, traffic weighting, seller misconduct or market share is inferred.

**Load and service.** In the first 10,000 [Azure conversation requests](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md), median input/output are 1,033/136 tokens, median interarrival time 0.119 s and gap CV 1.073. Token Market direct transfer has 39,600 purchases with medians 337/2 and output cap 96. Tokenizers, tasks, dates and products differ. Simultaneous rounds have no wall-clock mapping. See [summary](../open/workload.json) and [optional online check](refresh_trace.py). The digest covers the received HTTP body. Retrieving a longer file may change the digest. Credit Microsoft Azure Public Dataset, Splitwise, ISCA 2024, CC BY. Three historical SiliconFlow checks (M3, M6, M9) returned two tokens each in 6.354, 4.237 and 0.842 s. One request per model cannot calibrate throughput, queues or rejection rates.

**Utility.** The fixed-service mean saving for Dynamic relative to Solo is 30.18 simulated micro-CNY per task. In the archived audited market the corresponding saving is 27.50 at a standard wallet and 1.76 at half budget. The half-budget fee interval includes zero. The standard-budget joint test misses the 0.05 threshold after adjustment. The [displayed comparison](../data/wallet.csv) covers two buyers only. The archive retains 56 policy, environment and budget combinations with 24 openings. Static rules have one seed and fitted policies have five. `audit-market` reconciles 60 historical paired seed differences from panel totals. The private shop mapping and fresh audited execution are excluded. The six contract-restricted adaptations have only fixed-service results.

**Supply sensitivity.** Shared and thin use measured service paths, a regenerated catalogue, all contracts honored and one capacity window per round with two slots per shop. Six seats have separate wallets, five opponents choose D8/D9/D8/D5/D8. Priority is shuffled per round. Each buyer completes its steps before the next buyer acts. Opponents reuse offset tasks. Thin samples 3/5/4 shops for M6/M8/M9 within each wallet. This also changes available prices. Run both commands with seeds 12–16. The [paired results](../data/sensitivity.csv) average 8.047 vs 8.229 correct per 40 and 167.82 vs 187.42 micro-CNY per task. This is one illustrative buyer. There is no inference about real seller behavior or the causal effect of supplier count alone.

**结论边界。** 目前支持对受控市场中的决策差异做实验。36 店和每店两席属于实验设计。外部数据表明供给、相对价格和任务长度存在偏差，不能据此宣称复原了行业市场。
