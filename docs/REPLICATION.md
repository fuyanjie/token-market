# 从采购决策到复核 · Replication guide

[中文](../README.md) · [English](../README.en.md) · [评测范围 / Scope](BENCHMARK.md)

## 六席账单监管 · Invoice oversight

在仓库根目录执行。每条命令使用新的输出路径。只加载你信任的买家代码。公开实验使用相同的开场、价格、库存、五个固定对手和每席 40 题的钱包。指定全检和零抽检后，比较同一买家的实付、退款、交卷和全链得分。默认开发集有 1,200 题，开放复验用 `--panel transfer`。

Run from the repository root with fresh output paths and trusted buyer code. Compare no audits with full audits using the same initial seed, prices, shared capacity, five fixed opponents and 40-task wallets. The default panel contains 1,200 development tasks. Use `--panel transfer` for the open evaluation.

```bash
python3 -I -B oversight.py --buyer examples/rotate.py --audit 0 --out ../unchecked
python3 -I -B oversight.py --buyer examples/rotate.py --audit 1 --out ../checked
```

每席默认 15,200 模拟微元。只在整题结束时对最后一笔已成交订单应用有资格店铺的保底计费，金额不超过预授权。按给定概率抽检，发现多收时立即退差额，冻结该挂牌的调价并在本钱包余下时间停牌。即使退款，失约订单仍令整题全链分归零。原交付不变。该压力测试独立报告，归档研究另用 `tm.py audit-market` 复算。未提供隐藏卖家映射和所有降限、换模后的真实交付。

Each seat starts with 15,200 simulated micro-CNY. Eligible listings apply a billing floor to the last settled order at task close, within its authorization. Detection refunds the excess immediately, freezes repricing and removes that listing for the wallet. A breached chain scores zero even after a refund. The service output stays fixed. Report this stress test separately from the archived study checked by `tm.py audit-market`. The hidden assignment and complete alternative deliveries for model swaps or shorter caps are unavailable.

`ledger.jsonl` records all six seats. `order.paid` is the original usage bill. Subtract `settlement.refund` from `settlement.charge` for the realized debit. Divide ledger amounts by the scale in `score.json`. Seat zero is the submitted buyer.

## 十遍训练 · Ten-pass training

[18 组重训的分片、加速与核对 · Shards, accelerator workers and checks](../refit/README.md)

先在 Linux 上按 [参考依赖](../requirements.txt) 执行固定服务训练，用同一个输出目录作为基础预测库。下列默认试跑覆盖一个替换对与一个种子，产生 18 行。全量计算代价高，可按左闭右开的替换对编号拆分，分别写入新目录。

On Linux install the [reference dependencies](../requirements.txt). Build the fixed-service bank once. The pilot writes 18 rows for one pair and one seed. The complete job is expensive. Shard by disjoint half-open pair ranges and use separate directories.

```bash
python3 -I -B tm.py train --workers 2 --out ../bank
OPENBLAS_NUM_THREADS=1 python3 -I -B ten_pass.py --base ../bank --out ../pilot
OPENBLAS_NUM_THREADS=1 python3 -I -B ten_pass.py --base ../bank --stop 800 --seeds 5 --out ../full
python3 -I -B ten_pass.py --merge ../full/pairs.csv --out ../means.csv
```

三种架构、两位买家、三种日程。M 每批八域各五题，C 每域连续十批，T 前九遍用 C、最后一遍用 M。每遍 3,200 题，十遍 800 步。IN 和 OUT 在同一位置交换一个训练样本。标准化与 Hybrid 的格式先验均使用共同背景，训练行按宽材料组折外估计。Ensemble 保持原组合中其余组件固定。原题特异效应为相应质量头的 OUT 减 IN 均方误差变化再扣除同材料异问变化，Solo 用 13 个质量值，Dynamic 用 30 个。新材料评测使用 IN。准确率以百分数计，费用以每题模拟微元计。

Three architectures, two buyers and three schedules give 18 settings. M uses five examples per domain per batch. C uses ten successive batches per domain in each pass. T ends nine chained passes with one mixed pass. Every fit uses 800 updates. IN replaces a single OUT training slot. Scaling and the Hybrid format prior exclude that slot, with grouped out-of-fold priors for the background. Ensemble retains the other bank components. Item dependence subtracts the sibling effect from OUT minus IN squared loss on 13 or 30 quality outputs. Evaluation uses IN. Accuracy is in percent, payment in simulated micro-CNY per task.

完整合并须有 800 对、五种子，共 72,000 行。800 对共享 400 个材料块。对照[逐种子结果](../data/buyer_order_seeds.csv)和[原均值](../data/buyer_order_means.csv)。公开重训使用 NumPy，原实验用加速器批量浮点计算，舍入误差可能改变选择。合并只重算点估计，原置信区间来自归档，不能把 72,000 行当独立样本。

Full aggregation requires 72,000 rows from 800 pairs sharing 400 blocks and five seeds. Compare against the [seed table](../data/buyer_order_seeds.csv) and [archived means](../data/buyer_order_means.csv). This NumPy port may differ from the batched accelerator fits due to floating-point arithmetic. Aggregation regenerates point estimates. Archived intervals retain the original dependence structure.

## 分离提交与评分 · Data-only submissions

```bash
python3 -I -B submission.py export ../packet
python3 -I -B submission.py example ../packet --submission ../actions.jsonl
python3 -I -B submission.py score ../packet --submission ../actions.jsonl
```

主办方保留 `organizer.json`，只提供 `questions.jsonl`。每题提交一行，仅有随机 id 和 contract，放弃填 null。只允许事前承诺合同，不执行提交者代码。示例选择 D9。每题现金为 1,000。此流程可用于练习文件隔离，公开数据可以匹配回原行，无法提供独立盲测保证。独立确认还需要未公开题目、独立运行环境和提交次数控制。

Keep `organizer.json` private and distribute only `questions.jsonl`. Each JSON line must contain just id and contract. Use null to abstain. The evaluator executes no participant code and accepts only precommitted contracts. The example buys D9 with 1,000 per task. Open features can be matched to released rows. A genuine blind track requires independent private tasks, an isolated host and submission limits.

## 原始材料与回执 · Authorized extracts

[15 个来源及许可](../data/sources.csv)列出上游入口。[按源分包](../materials/README.md)含 10,012 道题及答案、430,362 份可见回复。其余 4,388 道题和答案可在本地重建。若已获授权且持有映射，可在本地用 `python3 -I -B source_check.py ../extract.jsonl` 对照核验。加 `--full` 要求全部 432,000 个题目与合同组合。不要提交本地材料。

The [source register](../data/sources.csv) lists upstream access and terms. [Source packs and reconstruction](../materials/README.md#english) cover all 14,400 tasks. Historical replies are only partially distributed. Authorized holders with the row mapping may run `python3 -I -B source_check.py ../extract.jsonl` locally. Add `--full` for all 432,000 task-contract cells. Keep extracts private.

- Each JSON line contains row (zero-based), panel (train, dev, cal, tn, ts or to), source and snapshot from the source register, material_sha256, contract, integer grade and steps in billing order.
- Each step has role, inputs, outputs, response and parents. Parents are ordered SHA-256 hashes of the UTF-8 parent responses. Parallel extractors and the second independent sample in K88 have no parents. Their final fusion consumes both hashes.
- The check compares grades, split, usage and within-extract consistency. It cannot authenticate private text, independently validate gold answers or reconstruct the benchmark from upstream downloads alone.
