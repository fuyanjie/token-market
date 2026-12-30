# Token Market · 基准评测范围

[项目首页](../README.md) · [English](#english) · [数据卡](DATA.md) · [买家回调](RESEARCH.md) · [可复核方法](METHODS.md)

**主任务是离线采购决策。** 每题先给买家公开特征和现金上限。首单付费后，买家可以读取回执并选择合法后继。评测器按缓存得分、逐步预授权和实际使用量结算。下载者可以换自己的买家。[核验材料](../materials/README.md)按来源提供题面、标签及部分回复。隐藏卖家映射不分发。更改提示或使用菜单外路径需要相应的真实交付。

| 我想做什么 | 从哪里开始 | 能核对的内容 |
|---|---|---|
| 核对下载完整性 | `tm.py check` · `examples/check_results.py` | 文件清单、15 种方法、分区汇总、归档的统计对照 |
| 检查数据 | `tm.py validate` | 六个分区、30 种合同、用量、账单、记忆干预隔离、实验输入指纹 |
| 评测自己的买家 | `tm.py real` · `tm.py compare` | 逐题轨迹、全部到达正确率、均费、调用和提交率。参考表为五种子均值 |
| 改变供给 | `tm.py shared` · `tm.py thin` | 六席连续钱包，默认每席 12,000 模拟微元，卖家履约，五席采用固定规则 |
| 核对监管研究 | `tm.py audit-market` | 56 组已存市场记录的聚合值。标准钱包为 15,200 微元，归档区间用原表 |
| 重训买家 | `tm.py train` · `tm.py train-six` | Linux 上用公开特征重训固定服务控制器。九种文献方法为合同受限适配 |
| 复核记忆实验 | `tm.py memory` · `examples/buyer_order.py` | 八遍干预可重训。十遍的 [18 组买家重训](../refit/README.md)提供逐种子表、均值和归档区间 |
| 调试接口 | `tm.py evaluate` · `tm.py mix` | 前者为合成练习，后者为无现金上限的固定组合。两者单独报告 |

[十遍重训、六席账单监管、提交和原始材料核对 · Additional workflows](REPLICATION.md)

### 运行和提交记录

在包外使用新的输出目录。在拟合区训练，在开发区选择策略，冻结后再进入开放复验。`fit` 只收到 8,000 道拟合题。校准区与开发区分开，外部买家的 `--panel` 不开放校准标签。`choose` 不能读取评分文件、未购结果、来源标签或未来账单。离线执行依赖参与者遵守协议，主办方若接收不可信代码，需另设受控隔离环境。禁止用成绩回调参数后再称独立验证。

```bash
python3 -I -B tm.py check
python3 -I -B examples/check_results.py
python3 -I -B tm.py validate
python3 -I -B -m unittest discover -v
cp examples/real_buyer.py ../buyer.py
python3 -I -B tm.py real --panel dev --buyer ../buyer.py --out ../trial
# Freeze buyer.py before evaluating on transfer.
python3 -I -B tm.py real --panel transfer --budget 1000 --buyer ../buyer.py --out ../evaluation
python3 -I -B tm.py compare --run ../evaluation --out ../comparison
```

提交结果时保留买家代码和自用依赖、`score.json`、`orders.jsonl`、`summary.json`、`comparison.csv`。记录包清单的 SHA-256、训练监督、调参预算、随机种子及使用的额外计算。只分享已获授权的内容。`--seed` 控制到达顺序及公开市场随机流，买家须自行固定内部随机数。参考表对五个训练种子取均值，单次外部买家的偏差不支持显著性主张。

`compare` 只接受主口径，每题现金 1,000、4,400 题、固定服务。核对逐题路径、回执、余额、得分可行性及各分区汇总。原日志的 `contract` 可能是未完成的合同，不能据此断定最终采纳了哪份答案。当保留首答和采纳后答都合法且判分不同，`ambiguous_retention_scores` 单列这类题数。该检查不能证明买家未查看离线标签或证明实际采纳行为。

**可选的买家复核。** 默认只检查账本。只在信任原买家代码时，显式加入 `--buyer` 执行复跑。程序先比对原始买家文件哈希，再按同样的任务顺序逐单核对结果和费用，输出 `retention.csv`。`kept_first` 为 1 表示保留首答。采纳记录描述本次复跑。在两份答案同分时无法反推原记录的采纳行为。随机买家须自己固定随机流，依赖和配置也要另行保留。

```bash
python3 -I -B tm.py compare --run ../evaluation --buyer ../buyer.py --out ../replayed
```

### 如何读数据

- 14,400 题按材料簇划分。开放复验由 2,000 道同域题、1,200 道留来源题和 1,200 道未见组合题组成。1,100 个核心簇合并成 1,098 个宽关联组。排除与拟合、开发或校准有关联的 76 题后余 4,324 题。关联本身不证明泄露。原问 186 题，规则派生 4,214 题。开放结果均已分析。
- `open/context.npz` 给出分区、267 维主特征、40 维补充特征、格式及长度。`open/engine.npz` 和 `open/usage.npz` 由评测端结算使用。30 列顺序见 [spec.json](../open/spec.json)，包含 13 种单笔和 17 种多单。47 个角色槽中 43 个启用。多份合同可共享同一调用。
- 每步先按上限冻结，扣实付并释放差额。`paid` 和 `reserve` 的数组值除以十亿得到模拟微元。完成整份合同所需的现金峰值为各步“此前累计实付＋本步预授权”的最大值。并行分支可按顺序结算，后结算的分支未必读取先结算的输出。
- 主表的固定服务费用能由[公开目录](../market.json)还原。先按开盘价阶调整挂牌基准价，对每款找到可由同一挂牌同时实现的最低输入、输出单价。24 次轮换的最低价对一致。按“输入量 × 输入价＋可见输出量 × 输出价”复算实付，将可见输出量换为合同上限即可复算预授权。共 777,600 个计费步骤，对应 619,200 个启用的题目与角色组合。步骤重复引用交付，不能用来统计物理请求。
- `contracts.csv` 中 `empty` 和 `at_cap` 按至少一个步骤满足条件的题数计数。`validate` 从数组回算 240 行统计。`valid` 只核对计数界限，完整解析和语义正确性需要原始回答与独立参考。
- 八遍训练归档含 800 对替换，共享 400 个材料块，宽关联下为 364 组。五种子、四日程、三干预臂形成 48,000 次拟合。十遍领域对照单独汇总，两套实验不能合并计数。材料、题、路径和重复训练也不能充当同一类独立样本。

## English

[Project](../README.en.md) · [Data](DATA.md) · [Buyer callbacks](RESEARCH.md) · [Methods](METHODS.en.md)

**This is an offline buyer benchmark.** A buyer uses public features, selects a paid contract and may react to purchased receipts. The evaluator replays recorded outcomes and settles step costs. [Audit materials](../materials/README.md#english) include task text, labels and a subset of replies. Private seller assignments remain restricted. Arbitrary prompting, new workflows, a live hidden leaderboard and original regulated-market execution require a separate environment.

| Task | Entry point | Scope |
|---|---|---|
| Verify files and results | `check`, `examples/check_results.py` | Checksums and aggregate reference tables |
| Reconcile data | `validate` | Six splits, 432,000 task-contract cells, usage, charges, probes and pinned inputs |
| Evaluate a buyer | `real`, `compare` | Individual bills, accuracy over all arrivals, fee, calls and submission rate |
| Test supply | `shared`, `thin` | Six compliant seats, five fixed opponents, 12,000 per wallet by default |
| Inspect archived markets | `audit-market` | Recompute aggregates for 56 settings. The archived standard wallet holds 15,200 |
| Refit policies | `train`, `train-six` | Fixed-service controllers on Linux. All nine literature methods use restricted adaptations |
| Check memory | `memory`, `examples/buyer_order.py` | Eight-pass refits and separate ten-pass summaries for 18 buyer settings |
| Practice | `evaluate`, `mix` | A synthetic buyer exercise and an uncapped static portfolio |

Use the commands above after installing the [dependencies](../requirements.txt). Only the first two checks use the standard library alone. Use fresh output folders outside the package. Train on the 8,000 rows exposed to `fit`, select on development and freeze before transfer. The external callback API withholds calibration labels. Do not read scoring files, unpurchased outcomes, source tags or future charges. Local code runs with the caller's permissions. Execute only trusted buyers. A competition would require independent policy isolation.

Keep the buyer code, dependencies, tuning budget, training feedback, seeds, manifest digest, `score.json`, `orders.jsonl`, `summary.json` and `comparison.csv`. Record extra computation separately. The evaluator seed controls arrival order and public market randomness. Set seeds inside the buyer as well. `compare` requires 4,400 fixed-service tasks and a cash cap of 1,000 simulated micro-CNY per task. It checks legal paths, receipts, balances, attainable scores and split summaries. If the first and last answers can both be retained and score differently, the archive cannot identify the final choice. See `ambiguous_retention_scores`. The check cannot certify fair information use. Differences from five-seed reference means are descriptive.

By default `compare` never executes buyer code. To rerun a trusted deterministic buyer, pass `--buyer ../buyer.py` as shown above. This verifies the buyer file hash, replays every task and reports the new retention choices in `retention.csv`. When both answers score identically the original retention choice cannot be inferred. A file hash does not cover imported dependencies or random state.

The core transfer panel has 1,100 material clusters in 1,098 broader groups. Excluding broad links to fitting, development and calibration leaves 4,324 tasks. The public results are exploratory. There are 13 single-order and 17 multi-order contracts with 43 active role slots among 47. The array order follows [spec.json](../open/spec.json). Divide integer payments and holds by a billion for simulated micro-CNY. Peak cash is the maximum over steps of prior payments plus the current hold. Parallel branches can settle in sequence without consuming one another’s replies. Task-level empty and cap counts include any affected step. Validity counts are bounds-checked only. Answer semantics require independent references.

For fixed service, apply the opening price steps to [the catalogue](../market.json). Each model has an attainable listing at the joint minimum input and output rates. The minima agree across all 24 rotations. Multiply inputs and visible outputs by their respective rates and sum the results. For holds, substitute the output cap for visible outputs. The 777,600 contract steps reuse 619,200 active task-role slots. Neither count establishes physical requests.

The eight-pass archive has 800 replacements sharing 400 core blocks or 364 broader blocks. Five seeds, four schedules and three arms yield 48,000 fits. The ten-pass comparisons use separate seed tables. Keep these denominators distinct.
