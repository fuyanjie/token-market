## Benchmark release (Datasets & Benchmarks track)

This repository is a **reproducible cross-border reasoning-token market simulator** used as a
**benchmark generator** (not an order-book / CLOB). The research claim for the Datasets & Benchmarks
paper is the **platform + evaluation protocol**; deterrence methods stay in a separate methods paper.

### Five platform layers ↔ code

| Layer | Code |
|---|---|
| 1. Admission / compliance | `tokenmarket/gateway.py`, `compliance.py` |
| 2. Routing / portfolio procurement (not an order book) | `matching.py`, `portfolio.py`, `buyers.py`, `baselines.py` |
| 3. Escrow settlement (`locked→settled/slashed`; **default OFF**) | `sim.py`, `audit_v6.py` |
| 4. Oversight audit (fixed `a`; optional delist / adaptive; **default OFF**) | `strategic.py`, `audit_v6.py` |
| 5. Feedback & trails | `feedback.py`, `logging_schema.py` |

### v1 publishable export (five JSONL files)

See field dictionary + samples: [`docs/DATA_SCHEMA.md`](docs/DATA_SCHEMA.md).

| File | Contents |
|---|---|
| `sellers.jsonl` | seller catalog |
| `buyers.jsonl` | buyer demand / compliance profile |
| `orders.jsonl` | order flow (from `logging_schema`) |
| `audits.jsonl` | audit events joined by `order_id` |
| `episodes.jsonl` | protocol + **primary board** metrics |

**Primary board** (from `episodes.jsonl`): `active_attack_rate` + `fraud_share`.  
**Secondary**: `J`, learned q. **Immediate-feedback J is NOT the primary ranking.**  
No `ledger.jsonl` / `events.jsonl` on disk (derive via `orders ⋈ audits`). Internal caches are not part of the release.

### One-click commands

```bash
# five-layer JSONL + knobs yaml (mock backend, no GPU)
/workspace/tmvenv/bin/python scripts/export_benchmark_layers.py \
  --out exports/latest --seed 0 --n-tasks 48 --learning

# knobs only (a, π, L, reputation_rounds, ...)
/workspace/tmvenv/bin/python scripts/export_config.py

# standard tasks T1–T3 (fixed seeds)
/workspace/tmvenv/bin/python scripts/run_benchmark_tasks.py --smoke          # fast
/workspace/tmvenv/bin/python scripts/run_benchmark_tasks.py --tasks T1 T2 T3

# leaderboard: three tables (attack, fraud, J-secondary)
/workspace/tmvenv/bin/python scripts/run_leaderboard.py --smoke
```

Config: `configs/benchmark/default.yaml` (seeds `[0,1,2]`; v6 switches remain off).

---

# Token Market v11 · 跨境推理服务市场模拟与买方采购评测

一个**纯虚拟**的跨境推理 token 交易平台（cross-border reasoning-token marketplace）研究沙盒。
CN / SG / BR 三个司法辖区（jurisdiction）的买方（buyers）向卖方（sellers）购买"推理 token"来解答有标准答案的推理题。
v2 的两个卖方是**真实运行的本地小模型**（Qwen2.5-1.5B / 0.5B-Instruct，CPU），一个卖方是模拟模型（MockLLM）。

**v11 扩展市场。** 买家仍来自中国（CN）、新加坡（SG）和巴西（BR）。七国配置在这三地的卖家之外，增加德国、韩国、新西兰和加拿大的店铺，共 94 家虚拟店。平台复用本地 Qwen2.5-Instruct 系列 0.5B、1.5B、3B 和 7B 的真实输出，比较六科选择题、数学长题和可执行代码的采购结果。94 家店中，82 家可在混合采购中提供真实同题输出，另 12 家使用 MockLLM。

> ⚠️ **免责声明（Disclaimer）**：合规规则仅为**简化模拟（simplified simulation）**，条款编号只作标签使用，
> **不构成法律意见（NOT legal advice）**。价格、预算、通道费均为合成数据（synthetic）。默认不调用任何真实 API，不需要任何 API key。

买家有一笔预算，要买一批答案。下单前，他能看到报价、服务承诺和已经返回的质量记录；收到答案后，也只有一部分订单能及时验出对错。Token Market 用同一批订单比较不同市场规则，问两个问题：**卖家在这些规则下怎样报价和交付？买家最后花了多少钱，买到了多少份正确且履约的服务？**

## v11 新增：七国卖方市场、买方采购策略、多科目任务与服务档位

### **1. 卖方市场：同一种模型可以由不同的店以不同合同出售**

| 市场 | 店铺怎样组成 | 可以检验什么 |
|---|---|---|
| 40 店基础市场 | 中国、新加坡、巴西共 40 店，31 家诚实店，以及换模、截短多计费、按难度降级各 3 家 | 供给、报价与反馈变化时，买家能买到多少合格答案 |
| 46 店供给对照（v10） | 从原 40 店独立增开 6 店。三地各开一家 3B 和一家 7B，另设六家都卖 1.5B 的等容量对照 | 分开估计增加店数和提高模型规格的作用 |
| 82 店合同市场（v11） | 从原 40 店独立扩容，三地各加 14 店。每地有两家新增 1.5B 店，3B、7B 各六家 | 同地、同型号、同挂牌价时，比较诚实交付、换模、截短多计费、按难度降级、额外输入收费和处理地区承诺 |
| 94 店七国市场（v11） | 保留全部 82 家，再加德国 2、韩国 4、新西兰 2、加拿大 4 家。买家仍在中国、新加坡、巴西 | 比较卖家能否被选中，以及下单后实际用途、执行地点和备用地点是否符合约定 |

**不同国家在模拟中具体改变了什么？** 德国场景改变巴西买家的目的地准入资格；韩国场景比较主机故障后留在本国或转往新加坡；新西兰店可加价 25% 承诺仅处理本单；加拿大场景区分获准在魁北克处理和故障后转往安大略。价格、授权与故障概率均为实验参数。买家按可见报价和条款选店；后台留存的实际模型、真实降档名单和执行地点用于事后评分。[82 店逐店配置](results/seller_contracts82/prices.csv) · [七国配置](configs/seller_contracts/market94.yaml)

| 短题市场与规则 | 成交 / 9,600 | 答对 | 正确且履约 | 实付（含审计） |
|---|---:|---:|---:|---:|
| 82 店，可负担候选内固定抽签 | 8,639 | 7,038 | 5,199 | 262.52 |
| 94 店，同样抽签，普通条款与自动转发 | 8,640 | 7,203 | 5,510 | 266.64 |
| 94 店，按订单购买用途保护、拦截未获授权的转发 | 8,615 | 7,176 | **5,569** | **266.63** |

最后两组只改变合同执行规则。加强保护后，少成交 25 单、少答对 27 单，却多得到 **59 份合格交付**。其中，按需购买用途条款单独就带来了这 59 份增量；路径授权另将 18 次未经授权的转发全部拦下。82 店的另一组对照也能看见这个差别：两组同样答对 7,046 单，允许偏离处理地承诺时，合格交付从 6,458 降到 6,144 份。[七国六组对照](results/expanded_suite/countries.csv) · [82 店合同结算](results/seller_contracts82/summary.csv)

### **2. 买方策略：买哪家、愿意为什么加价、成交后验哪单**

买方在四个时点做决定：接不接这笔订单、向谁买、买什么合同、交付以后花核验费查什么。下单只使用报价、剩余预算、任务特征和已经到达的证据。真实换模名单、当单正误以及未购买模型的同题答案留给评测端计分。

#### 94 店短题主对照：11 条规则，15 组结果

四种购买目的各跑紧、宽两档预算（0.5 倍、2 倍），另有七条回执规则在标准预算运行（1 倍），共 **4 × 2 + 7 = 15 组**。每组都是同一批 9,600 个请求。采购实付含采购时的审计支出，单独购买正确性回执的验证费另列。购买目的组使用稀疏反馈，该组没有付费回执统计，以“—”表示。

| 规则（运行名） | 买家实际做什么 |
|---|---|
| 有可负担报价就买（`mandatory`） | 从买得起的候选中选预计正确收益减成本最高的一家。 |
| 允许放弃（`optional`） | 使用相同估值。如果最佳报价的预计净收益低于或等于放弃订单的收益，就不下单。 |
| 优先避免严重错答（`loss`） | 对满足高风险条件的任务计入额外错答损失；必要时愿意加价，也可以放弃。 |
| 优先按时验收（`acceptance`） | 综合这家店以往能否按要求及时交付、预计正确率和报价，决定购买或放弃。 |
| 不额外送验（`none`） | 按现有信息采购，不花费购买正确性回执。 |
| 随机送验（`random`） | 每满十笔成交，从中随机查一单。 |
| 错答风险优先（`risk`） | 综合预计答错概率与回执返回概率，优先验证更可能查出错答的订单。 |
| 决策价值优先（`value`） | 估计回执返回后，今后换店能带来多少收益，并计入回执能否及时返回。 |
| 个人自付、回执私用（`private`） | 买家用自己的核验额度，在预计收益超过验证费时购买；只有本人积累这条质量记录。 |
| 个人自付、回执共享（`shared`） | 仍由原买家承担验证费，已返回的质量记录供所有买家选店。 |
| 共同基金、回执共享（`fund`） | 从共用额度出资，以多个买家可能获得的决策收益决定送验，结果共享。 |

| 预算倍数 | 规则 | 成交 | 答对 | 合格 | 采购实付 | 送验 | 核验费 | 错答回执 | 按期正确证明 |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.5 | 可负担就买 | 9,158 | 6,111 | 5,815 | 100.20 | — | — | — | — |
| 0.5 | 允许放弃 | 9,158 | 6,111 | 5,815 | 100.20 | — | — | — | — |
| 0.5 | 避免严重错答 | 8,759 | 6,542 | 5,751 | 144.65 | — | — | — | — |
| 0.5 | 按时验收 | 9,393 | 5,851 | 5,851 | 67.67 | — | — | — | — |
| 2.0 | 可负担就买 | 9,600 | 6,406 | 6,103 | 106.41 | — | — | — | — |
| 2.0 | 允许放弃 | 9,600 | 6,406 | 6,103 | 106.41 | — | — | — | — |
| 2.0 | 避免严重错答 | 9,600 | 7,129 | 6,310 | 157.39 | — | — | — | — |
| 2.0 | 按时验收 | 9,600 | 5,967 | 5,967 | 69.29 | — | — | — | — |
| 1.0 | 不额外送验 | 9,600 | 6,958 | 6,400 | 135.89 | 0 | 0.0000 | 0 | 0 |
| 1.0 | 随机送验 | 9,600 | 6,610 | 6,077 | 118.57 | 960 | 0.7344 | 190 | 317 |
| 1.0 | 错答风险优先 | 9,600 | 6,783 | 6,234 | 127.75 | 960 | 0.7344 | 449 | 373 |
| 1.0 | 决策价值优先 | 9,600 | 6,538 | 6,133 | 110.68 | 960 | 0.7344 | 242 | 567 |
| 1.0 | 个人自付私用 | 9,600 | 6,602 | 6,202 | 112.42 | 887 | 0.6786 | 209 | 456 |
| 1.0 | 个人自付共享 | 9,600 | 6,451 | 6,149 | 106.32 | 879 | 0.6724 | 239 | 511 |
| 1.0 | 共同基金共享 | 9,600 | 6,232 | 5,915 | 95.57 | 936 | 0.7160 | 264 | 614 |

“可负担就买”和“允许放弃”在这两档预算下成交与结果一致。错答风险优先和决策价值优先都送验 960 单，前者查出错答最多（449 份），后者拿到的按期正确证明最多（567 份）。15 组对四个新增地区的成交均为 0。[购买目的实现](tokenmarket/purpose.py) · [核验与出资实现](scripts/run_buyer_receipts.py) · [94 店运行入口](scripts/run_market82_buyer_strategies.py) · [15 组原始结果](results/expanded_suite/buyers94_extended.csv)

#### 选店与组合采购：基础路由及 T5

| 策略 | 买家怎么做 | 代码名或适用面板 |
|---|---|---|
| 最便宜、挂牌最强、随机选一家 | 在候选店里选预计费用最低、预计质量最高，或等概率随机选。另有去掉合规硬筛的最低价基线。 | `single_cheapest_compliant`、`single_best_compliant`、`compliance_unaware_cheapest`；T5 的 `cheapest_eligible`、`strongest_eligible`、`random_eligible` |
| 置信度级联 | 从便宜店开始，答案缺失或置信度不足时，换一家预计质量至少相当的店继续买，直至达标或用完名额、预算。 | `cascade_compliant` |
| 多店投票 | 向质量排名靠前的最多 K 家店采购，再对答案投票。 | `vote_k_compliant` |
| 带审计的级联 | 把审计证据用于调整选店时的信任估计。可比较固定抽审率 5%、10%、20%，随机改变抽审强度，以及按卖家风险调整抽审率；另有去掉合规硬筛的对照。 | `audited_compliance_cascade`、`audited_cascade_unfiltered`；D3 为固定 10% 抽审基线的历史别名 |
| PILOT | 在预算约束下结合任务特征、模型先验与已收到的反馈，在线学习选哪家。 | 简化版 `pilot`、`pilot_compliant`；协议版 `pilot_v1`、`pilot_v1_compliant` |
| StageRoute | 根据任务、卖家质量估计与成本做路由。协议版同时考虑分阶段部署与逐请求分配。 | 简化版 `stageroute`、`stageroute_compliant`；协议版 `stageroute_v1`、`stageroute_v1_compliant` |
| 两阶段任务推荐 | 用历史交易训练逻辑回归或梯度提升树，先估计各店交付成功的概率，再从达到阈值的候选中按预计账单选店。 | `t5_logreg`、`t5_gbdt`，经 `t5_recommender_compliant` 接入 |

**T5 正式对照共七种**：两阶段逻辑回归、两阶段梯度提升树、最低预计费用、挂牌最强、随机、PILOT、StageRoute。收集训练日志另用“80% 选最强、20% 随机探索”。PILOT 和 StageRoute 是适配到本市场的已有方法。注册表中的 `cheapest_fixed`、`strongest_fixed` 对应两个固定路由；`pilot`、`stageroute` 在方法注册表指合规协议版，`pilot_v01`、`stageroute_v01` 指合规简化版。[路由入口](tokenmarket/portfolio.py) · [方法名与别名](tokenmarket/registry.py) · [T5 七种方法](scripts/run_t5_eval.py) · [训练行为与选店实现](tokenmarket/t5_models.py)

#### 质量、合同及交付后的核查：各专门面板的买方选择

| 买家要决定什么 | 实际比较过的选择 | 在哪里评测 |
|---|---|---|
| 依据什么质量信息选店 | 只看挂牌、看历史正确率、看正确率和样本数、看总体质量档、看当前题型质量档。历史窗口另比卖家公布最好一段、平台合并全部三段、预先指定第一段。 | [质量披露](tokenmarket/disclosure.py) · [披露窗口](results/v8/window_summary.csv) |
| 同档时是否加价换店 | 同档按价格选；保留同档各店自己的题型估计；仅在估计质量提升抵得上差价时换；根据剩余预算和订单数预留资金后再决定。后三项为历史对照，主配置采用原题型分档。 | [五组逐单对照](studies/type_tier/five_arm_orders.csv) |
| 有身份线索时怎样选店 | 挂牌价优先、按历史质量档选、先避开有身份提示的店再按质量档选。分别在全市场任选、指定买 3B 或 7B 两种订单范围测试。指定型号时，挂牌 → 质量档让合格从 **4,710 → 5,683**，实付 **341.53 → 330.59**。 | [82 店选商](scripts/run_market82_buyers.py) · [指定型号结果](results/seller_contracts82/premium_buyer_trials.csv) |
| 买哪个模型、是否升级 | 双模型长题比较全买 3B、全买 7B、依总体历史决定是否升级、依题源历史决定是否升级。六科选择题用总体或分科历史，另比细分证据类型；独立代码订单比较全买 3B、全买 7B、按历史代码验收结果留预算升级。 | [长题采购](studies/dual_service/procurement.py) · [六科采购](results/expanded_suite/h143/out/subjects/routing.csv) · [细分证据](results/expanded_suite/h143/out/subjects/paired_history/replay.csv) · [代码采购](results/expanded_suite/h143/out/subjects/code_orders/totals.csv) |
| 下单时购买什么保护 | 普通采购或预订按期证明保障；按挂牌选店或避开已披露的额外输入费；只看承诺地区或用已到的处理地回执排除违约店。七国面板在可负担报价间固定抽签，分别比较普通采购、只按需买用途保护、只查备用地点授权、两者都做。 | [保障报价](README_v10.md) · [收费与地点回执](tokenmarket/contracts.py) · [七国合同](results/expanded_suite/countries.csv) |
| 怎样支付质量服务 | 历史结算面板比较按 token 用量付费、另付固定费、回执按期验对才付奖金。国家专项另比较全部买普通条款、逐单按需购买、全部买严格条款；故障重试比较按国家或细到省级授权。 | [结算协议](studies/quality_settlement/base_market/RESULTS.md) · [国家专项](studies/country_contracts/RESULTS.md) |
| 正确性回执送验哪单、给谁用 | 40 店每十笔验两单的面板比较随机、错答风险、同店同题型证据最少、原决策价值优先、按总体质量档与报价估计决策价值。回执另比只用于结算、付款买家私用、公开质量档。94 店标准预算的七组回执规则每满十笔成交最多验一单。 | [验证谁](studies/quality_settlement/base_market/verify_who/RESULTS.md) · [回执用途](studies/quality_settlement/base_market/receipt_access/summary.csv) |
| T4 查哪些风险订单 | 随机；按挂牌与交易量打分（A）；再加入交易历史、去掉时延（B）；纯风险、80% 风险加 20% 随机、全随机。按同一批订单和核验名额比较命中与覆盖。 | [风险评分 A/B](results/v6/t4/RESULTS.md) · [混合抽审](results/v7/audit_replay.csv) |
| T4 查哪些卖家 | 正式风险排名比较逻辑回归、梯度提升树和“低报价加计费异常”规则。自然市场另比随机、最近错答、按题型与证据量累计错答；有身份线索的市场再比随机、只看错答、身份提示加错答。48 场压力市场比较只查有证据的店、随机补查一家、补查两家、查满十家。 | [T4 正式评分](scripts/run_t4_eval.py) · [82 店逐场结果](results/seller_contracts82/premium_screen_trials.csv) · [自然与压力市场](README_v10.md) |
| 长题服务是否降档，有限名额先查谁 | 随机查；优先查交付文本触发报警的订单；报警优先加随机名额。买家先选送验对象，评测端再核对实际输出档位。 | [94 店档位抽查](results/expanded_suite/h117/out/tiers/market94_summary.csv) |

### **3. 科目与交付形式**

**六科选择题。** 题池覆盖数学、物理、计算机、世界史、阅读和金融，共 364 道，其中 84 道用于校准，112 道提供历史记录，168 道留作测试。买家只用测试前可见的成绩，在 0.5B、1.5B、3B、7B 四种 Qwen 服务中选店。下表比较同一报价条件下，两种策略各自实付多少、答对多少。

| 报价方式 | 每组实付（积分） | 按总体成绩选店（答对数） | 按分科成绩选店（答对数） |
|---|---:|---:|---:|
| 分级报价 | 336 | 67 / 168 | 81 / 168 |
| 统一报价 | 168 | 105 / 168 | 98 / 168 |

**可执行代码。** 同一批 13 道历史题，3B 和 7B 做选择题都答对 8 道；改为提交函数并运行全部隐藏用例，3B 有 8 道通过，7B 有 12 道通过。随后用 16 道独立编程题比较采购策略，每组预算上限均为 60 积分。一份代码通过该题全部隐藏用例才算合格。

| 采购策略 | 实付（积分） | 成交（单） | 合格代码（份） |
|---|---:|---:|---:|
| 全部选 3B | 48 | 16 | 11 |
| 全部选 7B | 60 | 12 | 9 |
| 按历史验收结果选店 | 60 | 16 | 10 |

选择题来自 MMLU、RACE 和 FinQA，编程订单改编自 MBPP，数学长题来自 GSM8K 和 MATH-500。历史题还可改变史料的可见性或替换第二份材料，观察同一模型会不会随证据改变答案。[六科题目与判分](studies/subjects/METHODS.md) · [分科采购](results/expanded_suite/h143/out/subjects/routing.csv) · [代码验收](results/expanded_suite/h143/out/subjects/code_orders/totals.csv) · [史料替换](results/expanded_suite/h143/out/subjects/stance_swap/pairs.csv)

### **4. 服务档位：同一个模型，这一单最多可以生成多长的答案？**

**服务档位是卖家为这笔订单承诺的输出上限。** 以 7B 长题订单为例，买家选“7B”确定由哪个模型答题，选“1,024 档”确定这个模型在本单最多可以生成 1,024 个输出 token。模型可以提前写完。另一处的**卖家质量分档**是平台根据过往可见成绩给店铺的高、中、低评级，帮助买家挑店；服务档位写进当单合同，用于验收交付。

**一笔实际订单。** 对 GSM8K 第 0008 题，买家付 2 积分订购 7B 的 1,024 档。三种交付都用同一个模型、同一道题和同一价格，只有卖家实际设置的输出上限不同。

| 约定上限 | 实际上限 | 实际生成 | 答案 | 这笔订单如何验收 |
|---:|---:|---:|---|---|
| 1,024 | 1,024 | 368 token | 正确 | 模型提前答完，按约交付 |
| 1,024 | 512 | 368 token | 正确，文本与上一行相同 | 卖家降低了约定上限，答案正确但档位违约 |
| 1,024 | 256 | 256 token | 错误 | 生成触顶，答案和档位两项都未通过 |

买家收到前两行的文本完全一样，只看答案无法识别这一次降档。模拟器保留实际生成设置用于事后验收；买家可以根据文本是否有完整的最终答案，决定把哪些订单送验。[逐单文本比对与生成长度](results/expanded_suite/h117/out/tiers/orders.csv)

**固定合同对照。** 同一批 48 道长题各向 3B、7B 买一次，共 96 单。3B 每单 1 积分，7B 每单 2 积分，每组都付 144 积分。这项实验把订单统一订在 1,024 档，分别回放卖家足档交付和两种降档交付。

| 每组 96 单 | 答对 | 答对且达到约定档位 |
|---|---:|---:|
| 实际上限 1,024 | 68 | 68 |
| 实际上限 512 | 55 | 0 |
| 实际上限 256 | 3 | 0 |

另在 94 店长题抽查中，每场 96 单只有 19 个核验名额。随机、文本报警优先、报警加随机三种规则分别预计抽到 **4.77、8.39、7.07** 单实际降档。这里的命中指被抽中的订单确实降档，报警本身只用于分配核验名额。[三档交付汇总](results/expanded_suite/h117/out/tiers/delivery.csv) · [94 店核验结果](results/expanded_suite/h117/out/tiers/market94_summary.csv)

### 联合评测：不同科目和服务档位共用一个钱包

在 94 店名册中，82 家可提供真实同题输出，另 12 家使用模拟后端。每场六位买家各有 88 积分，每位买家的六科选择题、代码和长题共用自己的钱包。每场 168 笔选择题、16 笔代码和 96 笔长题，20 场共 **5,600 个请求/组**。12 组对照沿用配对订单和相同授权。下表均启用用途保护和备用地点授权。

| 买家选商依据 | 指定店的长题上限 | 成交 | 答对或代码通过 | 合格交付 | 实付积分 |
|---|---:|---:|---:|---:|---:|
| 总体历史 | 1,024 | 5,583 | 2,431 | 2,129 | 7,773.98 |
| 分科历史 | 1,024 | 5,512 | 2,911 | **2,472** | 9,843.26 |
| 分科历史 | 512 | 5,512 | 2,845 | 2,224 | 9,843.26 |
| 分科历史 | 256 | 5,512 | 2,600 | 2,224 | 9,843.26 |

足档时，分科选商每场多拿 13–22 份，20 场合计多 **343 份**，其中阅读多 164 份、物理多 144 份。两组预算上限同为 10,560，分科组多花 **2,069.28**。因此每百积分的合格交付从 **27.39 降到 25.11**。同一分科策略下，部分店从 1,024 降到 512，实付相同、成交相同，答对或代码通过少了 **66** 份，最终合格却少了 **248** 份。后一个数字计入了答对但未按约提供服务档位的订单。[12 组完整结果](results/expanded_suite/mixed.csv) · [逐科目](results/expanded_suite/mixed_by_subject.csv) · [逐场](results/expanded_suite/mixed_by_seed.csv) · [联测协议与脚本入口](results/expanded_suite/REPORT.md)

## v6–v10 整合

[v9 完整实验记录](README_v9.md) · [v10 完整实验记录](README_v10.md) · [v11 联合评测结果](results/expanded_suite/REPORT.md)

### 卖方市场与交易平台

| 版本 | 卖家可以做什么，平台可以改变什么 |
|---|---|
| v6 | 在已有卖家交付与策略性降级的市场中，把挂牌质量、已公开的历史记录和后台实际交付分开。平台可控制哪部分正确性反馈揭示给买家。 |
| v7 | 卖家可受单店限容、单店停供或共享上游停供影响；平台可按题型披露卖家质量。限容时，冲击期间合格份数比正常多 34，恢复后少 193，全程少 159。 |
| v8 | 卖家可从三段历史中挑最好的一段披露。平台可合并三段或事先指定一段。改为合并后，两批成交订单上的评分高估分别从 **30.24 降至 23.40**、从 **28.33 降至 24.15** 个百分点。 |
| v9 | 质量进入结算和声誉。基础款按用量结算，按期验对可触发奖金；同一张回执可只用于结算，也可形成买家私有或全市场公开的质量记录。保持 40 家店，分别改变部分店的模型和报价，测量服务规格与价格如何改变采购结果。 |
| v10 | 卖家能按上轮销量、成本和利润调价。原 40 店从固定价改为自主价，总净利润 **30.3895 → 32.5330**，成交 **7,653 → 7,780**，买家合格交付 **5,611 → 5,510**。另设 46 店，增加按期证明保障，并给三国间六条有向验证线路分别配置回执返回率和延迟。 |

[供给冲击](results/v7/markets.csv) · [卖家成绩披露](results/v8/window_summary.csv) · [46 店扩容对照](studies/quality_settlement/base_market/v10_main/expanded/RESULTS.md) · [分版本实验与配置](README_v10.md)

### 买方评测

| 版本 | 买家面对的问题 | 基准测出了什么 |
|---|---|---|
| v6 | 反馈是否改变下一次选店？有限预算下，抽审和推荐各有什么用？ | 单步重放中有 **39/479** 次选择随最近一条反馈改变。近等支出下，挂牌 → 历史质量档，每百请求合格 **39.64 → 49.04** 份。T4 随机 → 风险抽审，每查十单命中 **1.38 → 4.49** 笔攻击；T5 每百请求合格 **29.19** 份，挂牌最强 **17.24**、预计最便宜 **47.69**。 |
| v7 | 总体分档与题型分档，哪种让同一预算买得更多？哪些订单有机会被查？ | 题型分档使成交 **6,785 → 7,190**，合格 **4,606 → 4,868**，主要收益来自多成交 405 单。独立 T4 留出市场中，给风险抽查混入 20% 随机后，有机会被查的订单从 **11.67% → 100%**，每查十单的预期命中从 **4.69 → 4.03**。 |
| v8 | 质量分数更准确，整笔预算的采购就更好吗？ | 每批 **4,800** 个评测请求。从卖家自选改为合并披露，在两组都成交且换店的订单中分别净多 **85、61** 份；计入少成交的订单后，合格总数分别为 **1,405 → 1,170、1,726 → 1,390**。 |
| v9 | 谁付验证费、哪单值得验、回执给谁用？ | 原 40 店，私有 → 公开分档，同预算合格 **4,996 → 5,611**，其中跨境多 **392** 份；跨境成交合格率 **78.05% → 71.39%**。另用 **96 道独立长题**，预算 80 时合格 **52 → 55**，预算 120 或 144 时 **72 → 67**。 |
| v10 | 多开店是否值得？获得更多及时证明，买家付出什么代价？ | 原 40 店合格 **5,611** 份，增开六家 1.5B 店得 **5,654** 份，增开三家 3B、三家 7B 得 **5,657** 份。等容量时模型组合相差 **3** 份。46 店中免费预订验证名额后，有证且合格 **615 → 777**，总合格 **5,657 → 5,476**。中国到新加坡的按期证明 **14 → 30** 时，中国买家全部合格答案 **1,976 → 1,962**。 |

v6 的 T4 数攻击订单，v10 的卖家核查数后续实际换模的店。后者分别评估原 20 场自然市场和 48 场独立压力市场，同时用诚实模型的重复采样检验身份误报。v7 的题型采购和供给冲击也各用一批 9,600 个请求。v9 双模型回放的 96 道测试题，与 v11 档位实验的 48 道底题、96 笔合同分属两套题池。[v6 反馈](results/v6/feedback/RESULTS.md) · [T4](results/v6/t4/RESULTS.md) · [T5](results/v6/t5/RESULTS.md) · [v7 逐单采购](results/v7/orders.csv) · [v7 抽查覆盖](results/v7/audit_replay.csv) · [v9 回执共享](studies/quality_settlement/base_market/receipt_access/summary.csv) · [v9 独立长题](studies/dual_service/receipt_access/summary.csv) · [v10 完整记录](README_v10.md)

# token-market v7：合规约束下的多模型组合采购 + 不完美审计下的策略性欺诈 + 延迟/稀疏结果反馈（Compliance-constrained Portfolio Purchasing under Strategic Fraud and Delayed / Sparse Outcome Feedback）

一个**纯虚拟**的跨境推理 token 交易平台（cross-border reasoning-token marketplace）研究沙盒。
CN / SG / BR 三个司法辖区（jurisdiction）的买方（buyers）向卖方（sellers）购买"推理 token"来解答有标准答案的推理题。
v2 的两个卖方是**真实运行的本地小模型**（Qwen2.5-1.5B / 0.5B-Instruct，CPU），一个卖方是模拟模型（MockLLM）。

> ⚠️ **免责声明（Disclaimer）**：合规规则仅为**简化模拟（simplified simulation）**，条款编号只作标签使用，
> **不构成法律意见（NOT legal advice）**。价格、预算、通道费均为合成数据（synthetic）。默认不调用任何真实 API，不需要任何 API key。

## v7 新增：题型分档、混合抽查与供给冲击（v7 additions）

按题型质量分档使用种子 **520–539** 的 9,600 个请求；供给冲击与质量分母核对使用种子 **700–719** 的另一批 9,600 个请求。T4 混合抽查单独使用种子 **62–79** 的 18 个留出市场。

### 1. 按题型披露卖家质量

买家下单时，平台按当前题型（算术、逻辑、数列或文字应用题）给候选卖家分档。分档只使用下单前已经公开的反馈。同题型记录较少时，平台参考该卖家的总体历史正确率；卖家还没有公开反馈时，沿用挂牌信息。

在种子 520–539 的 20 个配对市场中，每个市场使用相同的 480 个请求、报价、买家预算、核验安排和选商规则，只改变质量分档方式。本对照在下一笔账单将超出上限时停止采购，两组使用相同的硬预算上限，合格交付指订单成交、答案正确且没有攻击行为。

| 9,600 个请求合计 | 总体质量分档 | 按题型质量分档 | 变化 |
|---|---:|---:|---:|
| 实际支出 | 98.793 | 98.892 | +0.10% |
| 成交订单 | 6,785 | 7,190 | **+405 单** |
| 合格答案 | 4,606 | 4,868 | **+262 份** |
| 每百个请求获得的合格答案 | 47.98 | 50.71 | **+2.73 份** |

**同一预算上限下，合格答案从 4,606 份增至 4,868 份，主要来自多成交的 405 单。** 在两组都成交但选择不同卖家的 2,796 单中，按题型分档的合计账单从 39.979 降至 34.904，留出了购买后续订单的资金。成交订单中的合格比例分别为 67.89% 和 67.71%。[逐单对照数据](results/v7/orders.csv)

### 2. T4 混合抽查：同一核验预算下的命中与覆盖

在 PILOT 的 18 个留出市场（种子 62–79）中，将后 16 轮的成交订单按时间每 10 单分一批，每个完整批次查 1 单。三种规则各使用 271 个核验名额，对应同一批 2,710 笔订单。这里的纯风险组使用评分 B，v6 原有 T4 结果中的 4.49 对应评分 A。评分 B 在抽查前冻结，使用挂牌信息、成交量和交易历史。纯风险规则选批内风险最高的订单，并列时随机；混合规则在每批以 80% 的概率按风险选，以 20% 的概率从全部 10 单中等概率选。

| 抽查规则 | 每实际核验 10 单，预计查到的攻击单 | 有非零概率被查的订单占比 |
|---|---:|---:|
| 纯风险 | 4.69 | 11.67% |
| 80% 风险＋20% 随机 | 4.03 | 100.00% |
| 全随机 | 1.38 | 100.00% |

两项指标均按市场等权平均。加入 20% 随机抽查后，每查 10 单预计少命中 0.66 笔攻击单，有机会被查的订单占比从 11.67% 扩至 100%。这里的覆盖率表示抽查机会，三组实际核验比例均为 10%。[逐市场回放结果](results/v7/audit_replay.csv)

### 3. 供给冲击压力测试

本节使用另一批 20 个配对市场（种子 700–719，共 9,600 个请求）。在这批市场中，四种场景沿用相同的订单、报价、预算上限和按题型分档的选商规则。每个市场有 480 个请求，供给限制只在第 121–200 个请求生效，第 201 个请求起恢复正常供给。下表统计各阶段买到的合格答案总数（成交、答对且无攻击），三个阶段分别有 2,400、1,600 和 5,600 个请求。

| 供给场景 | 冲击前（1–120） | 冲击中（121–200） | 供给恢复后（201–480） | 全程 |
|---|---:|---:|---:|---:|
| 正常供给 | 1,655 | 1,102 | 2,181 | **4,938** |
| 容量受限（每店每轮最多接 1 单） | 1,655 | 1,136 | 1,988 | **4,779** |
| 单店停供（仅 s00） | 1,655 | 1,106 | 2,183 | **4,944** |
| 共享上游停供（s00 所在的模拟供应组） | 1,655 | 1,130 | 2,095 | **4,880** |

**只看冲击窗口，会把容量受限和共享上游停供的全程影响看反。** 与正常供给相比，容量受限时，冲击期间多买到 34 份合格答案，供给恢复后却少买到 193 份，全程净少 159 份。共享上游停供时，冲击期间多 28 份，恢复后少 86 份，全程净少 58 份。恢复的是卖家的接单能力，此前的支出和交易历史仍会影响后续订单。共享上游由模拟分组指定；单店与整组停供涉及的卖家数不同。[逐市场结果](results/v7/markets.csv) · [场景定义](scripts/run_supply_shocks.py)

### 4. 质量评测：分母核对

复用上一节的正常供给组（种子 700–719），20 个市场各发出 480 个请求。下表先汇总订单数再计算比例。正确性反馈指平台向买家揭示了这笔成交的对错；模拟器另有全部成交的正确性真值，可用于事后评测。

| 指标 | 分子（笔） | 分母（笔） | 结果 |
|---|---:|---|---:|
| 全部请求 | 9,600 | 全部请求 9,600 | 100.00% |
| 成交率 | 7,274 | 全部请求 9,600 | 75.77% |
| 正确性反馈覆盖率 | 1,441 | 成交订单 7,274 | 19.81% |
| 已反馈订单正确率 | 1,010 | 已揭示正确性反馈的订单 1,441 | 70.09% |
| 全部成交正确率 | 5,074 | 成交订单 7,274 | 69.76% |
| 每百个请求的合格交付 | 4,938 | 全部请求 9,600 | **51.44 份** |
| 成交订单合格率 | 4,938 | 成交订单 7,274 | 67.89% |

已反馈的 1,441 单包含答对和答错两种结果。全部成交中，5,074 单答对，其中 136 单发生了攻击，因此最终合格的是 4,938 单。评价买家在固定预算下买到了多少，应把未成交请求也计入分母。[正常供给逐单记录](results/v7/base_orders.csv) · [逐市场计数](results/v7/quality_checks.csv)

## v6 新增：买家反馈、质量披露与下游评估（v6 additions）

v5 已能模拟买家选择卖家、卖家交付答案和平台抽审，也能控制反馈延迟多久、有多少订单收到反馈。v6 增加了三个可以直接检验的问题：买家看到哪些反馈会改变下一单，平台披露哪些质量信息能让同样的预算买到更多合格答案，以及怎样用交易记录安排抽审和推荐卖家。

### 1. 模拟行为：让反馈改变下一次选商

平台支持优先揭示错答，并可在同一个决策点重放“收到这条反馈”和“撤回这条反馈”两种情况。固定任务、预算和候选卖家后，种子 20 的 479 次配对决策中，有 **39 次（8.14%）** 因最近一条反馈改变了选商。在另外 20 个配对市场中，PILOT 从随机揭示改为错答优先后，全部成交的正确率从 **76.06% 升至 81.92%**，每百个请求的合格交付从 **68.90 份升至 74.36 份**。两组实际反馈覆盖率分别为 19.53% 和 18.81%。[实验记录](results/v6/feedback/RESULTS.md)

### 2. 交易质量：让买家看到卖家的历史表现

平台区分卖家挂牌质量、买家从反馈中看到的正确率和全部成交的实际正确率，并支持四种披露方式。在 20 个紧预算市场中，每个市场有 480 个原始请求，四组实际支出的最大差距为目标支出的 0.77% 以内。一次合格交付须同时满足成交、答对且没有模拟器记录的攻击，未成交请求也计入分母。

| 买家下单前能看到什么 | 每百个请求获得的合格答案 | 成交中遇到攻击的比例 |
|---|---:|---:|
| 挂牌信息 | 39.64 份 | 17.78% |
| 历史正确率 | 45.28 份 | 8.90% |
| 历史正确率和样本数 | 44.36 份 | 10.25% |
| 按历史表现划分的质量档位 | **49.04 份** | **7.47%** |

在本轮自动买家的选商规则下，质量分档比只看挂牌信息每百个请求多获得约 **9.4 份合格答案**；按市场配对估计，95% 区间为 **6.47 至 12.56 份**。[质量披露对照](results/v6/quality_disclosure/RESULTS.md)

### 3. 下游任务：用同一批订单比较抽审和推荐

- **T4 卖方风险排序与抽审。** 用前 32 轮公开信息给卖家排风险，在后 16 轮按相同名额抽审。18 个留出市场中，每 10 个核验名额平均查到的攻击单，从随机抽查的 **1.38 笔升至按挂牌信息和交易量排序的 4.49 笔**。[T4 抽审回放](results/v6/t4/RESULTS.md)
- **T5 任务级卖方推荐。** 在 20 个实际支出相近的市场中，每百个请求的合格交付从“选挂牌最强卖家”的 **17.24 份升至 T5 的 29.19 份**。这项提升以挂牌最强为基线；同轮按预计价格选最便宜的卖家可获得 **47.69 份**。平台因此能分别衡量买到一份答案的可靠性和整笔预算买到的合格答案总数。[T5 等支出对照](results/v6/t5/RESULTS.md)

**复现（reproduce）**　以下命令从仓库根目录运行。单步对照按需开启，每个种子单独输出 `*.pairs.jsonl`。

```bash
# 错答优先：目标揭示率 20%，延迟一个请求
python scripts/run_v1.py --methods pilot --seeds 200 --resample-roster \
  --pi-grid 0.2 --feedback-rule wrong_priority --feedback-delay 1 \
  --out results/_smoke/v6_wrong_priority

# 完整反馈：重放种子 20 的单步选商决策
python scripts/run_v1.py --methods pilot --seeds 20 --resample-roster \
  --pi-grid 1 --single-step-trace --out results/_smoke/v6_trace
```

**回归验证**　反馈模块集成后，归档的 29,280 条交易（忽略运行时间戳）和 479 条单步对照记录均可复现。

完整复现命令见 [v6 实验说明](results/v6/README.md)。

## v5 新增：延迟 / 稀疏结果反馈消融（v5: delayed / sparse outcome-feedback ablation, F）

**研究定位更新（novelty framing）**：合规约束下的多模型组合采购 + 不完美审计下的策略性欺诈（swap + theft），
**在延迟 / 稀疏结果反馈（delayed / sparse outcome feedback）下**——这正是审计（audits）起作用的场景。
推理 token 长度不确定性仍然**降级**（不作为贡献点）。

**动机 / 假设（hypothesis）**：在**即时、完整**的结果反馈（immediate full feedback）下，PILOT+合规 与 StageRoute+合规
不付审计费也能逼近甚至超过 D3 的 J（v4 主表），因为 bandit 观察到正确性后学会避开欺诈卖方。
假设：反馈越**延迟**（delay L）或越**稀疏**（reveal prob π），D3 在 J 与欺诈抑制上的优势越大。

**反馈通道（feedback channel，`tokenmarket/feedback.py`）**：
- 结果反馈（outcome feedback）= 所购答案是否正确（bandit 的 reward / label）。在全局步 t（= 任务序号）购买后，
  标签以概率 π 被揭示（reveal），揭示的标签在步 t + L 交付（FIFO，按到期步排序，并在该步路由决策**之前**交付）；
  回合结束时尚未交付的标签：L 有限则以真实标签冲刷（flush），L = ∞（never）则永不交付。
- **只有标签被延迟 / 丢弃**：成本出现在买方自己的账单上，仍即时观测（PILOT 的预算分箱 budget bins、StageRoute 的成本估计）。
  为此两个路由器的 `update` 被拆成 `observe_cost`（即时）+ `learn`（标签）；`update` = 两者之和 = v3/v4 行为。
- **审计是独立信号（audits are a SEPARATE signal）**：D3 的审计（a = 0.1，identity + length，d_id = d_len = 0.9，P = 0.25）
  在任何反馈制度下都**即时**运行、罚没（slash）/下架卖方并更新 TrustModel；D3 的路由从不使用正确性标签，
  因此反馈通道只影响它的日志。两个 bandit **不审计**（audit rate = 0）。
- 配置：`market.feedback: {mode: immediate|delayed|sparse|delayed_sparse|never, delay_L: 0, reveal_prob: 1.0}`，
  默认 immediate（`run_sim.py` 默认指标与 v4 逐项一致；`joint_objective / baselines / cost_curves / imperfect_detection /
  token_theft / fraud_audit_threshold` 的 results 重跑后逐字节相同）。揭示抽样使用独立随机流 `feedback-{seed}`。
- 日志新增字段：`feedback_delay_L`（null = ∞）、`feedback_revealed`、`feedback_delivered_at`（交付步；= n_tasks 表示回合末冲刷；null = 永不）。

**实验 F**（`experiments.F`，3 seeds，缓存命中约 8 秒）：同一个 swap+theft 学习型策略卖方（同 J），预算 ×2；
延迟扫描 L ∈ {0, 5, 20, 50, ∞}（π = 1），稀疏扫描 π ∈ {1, 0.2, 0.05, 0}（L = 0），组合点 (20, 0.2)、(50, 0.05)。
输出 `results/feedback_ablation.{md,json,png}`。

| (L, π) | PILOT+合规 J / fraud | StageRoute+合规 J / fraud | **D3 J / fraud** | D3 − 最佳 bandit ΔJ |
|---|---|---|---|---|
| (0, 1) 即时 | 0.789 / 0.045 | 0.811 / 0.023 | 0.766 / 0.101 | −0.045 |
| (5, 1) | 0.785 / 0.044 | 0.814 / 0.017 | 0.766 / 0.101 | −0.047 |
| (20, 1) | 0.782 / 0.042 | 0.797 / 0.019 | 0.766 / 0.101 | −0.030 |
| (50, 1) | 0.748 / 0.076 | 0.788 / 0.024 | 0.766 / 0.101 | −0.022 |
| (∞, ·) never | −0.030 / 0.678 | 0.585 / 0.075 | 0.766 / 0.101 | **+0.181** |
| (0, 0.2) | 0.780 / 0.058 | 0.803 / 0.018 | 0.766 / 0.101 | −0.037 |
| (0, 0.05) | 0.673 / 0.135 | 0.681 / 0.097 | 0.766 / 0.101 | **+0.085** |
| (0, 0) | −0.030 / 0.678 | 0.585 / 0.075 | 0.766 / 0.101 | **+0.181** |
| (20, 0.2) | 0.747 / 0.070 | 0.752 / 0.048 | 0.766 / 0.101 | +0.014（在噪声内） |
| (50, 0.05) | 0.634 / 0.166 | 0.672 / 0.084 | 0.766 / 0.101 | **+0.094** |

卖方学到的攻击率 q_swap / q_theft：两个 bandit 下在所有制度中都保持 0.64–0.95（bandit **避开**攻击者，而不是**威慑**它）；
D3 下所有制度都是 0.08 / 0.08（审计不依赖结果反馈）。

**结论（verdict）：假设在方向上成立（HELD in direction）**。D3 相对最佳 bandit 的 J 优势随延迟 / 稀疏单调增大
（L 扫描 −0.045 → +0.181，π 扫描 −0.045 → +0.181），但：
1. 纯延迟（L ≤ 50，覆盖率 ≥ 0.90）和中度稀疏（π = 0.2）下 bandit 仍然胜出——480 个任务、3 个卖方，少量迟到标签已足够；
   D3 只在标签几乎没有（π ≤ 0.05）、完全没有（L = ∞ / π = 0）或“延迟 **且** 稀疏”（(50, 0.05)；(20, 0.2) 仅 +0.014，在噪声内）时胜出。
2. **欺诈份额（fraud_share）**上 D3（0.101）在任何制度下都不低于 StageRoute+合规：无标签时 StageRoute 的 LP 只剩成本信息，
   退化为“最便宜卖方”（准确率 0.62），**碰巧**避开了 seller_sg；无标签的 PILOT 则按声誉先验把 71% 的购买送给 sg（fraud 0.68）。
   D3 的优势体现在 J 和攻击率 q（威慑），而不是购买层面的欺诈份额。

**真实 vs 模拟（v5）**：正确性标签本身来自**真实**缓存的 Qwen 输出（与 v2–v4 相同，无新生成）；
反馈通道（延迟 L、揭示概率 π、冲刷规则）、审计、卖方学习规则、价格与预算均为**模拟**。

## v4 新增（v4 additions）

**研究定位 / 创新点（novelty framing）**：合规约束下的多模型组合采购（compliance-constrained portfolio purchasing）
+ **不完美审计（imperfect audits）下的策略性欺诈**（模型替换 model swap **与** token 盗刷 token theft），
在**联合目标（joint objective）J** 上与 PILOT 式 / StageRoute 式基线对比。
推理 token 长度不确定性**不再**作为贡献点（见下文“降级说明”）。

v2/v3 的行为、默认命令与测试保持不变：默认配置（`attack_modes_enabled: [swap]`）下 `run_sim.py` 的所有指标与 v3 逐项一致，
`results/fraud_audit_threshold.*` 与 `results/cost_curves.*` 重跑后逐字节相同；新随机流（`theft-*`、`length-audit-*`）不扰动旧的随机抽样。

| 部分 | 内容 | 输出 |
|---|---|---|
| **I** 不完美检测（imperfect detection） | 审计率 a × 检测概率 d ∈ {0.3,0.5,0.7,0.9,1.0}（**漏检率 / 假阴性率 miss rate = false-negative rate = 1−d**；假阳性 false positive = 0）× 罚金 P ∈ {0.1,0.5}；解析阈值 a\*(d) = saving/(d·P) 与学习型卖方的经验阈值 | `results/imperfect_detection.{md,json,png}` |
| **T** token 盗刷卖方（token-theft seller） | seller_sg 每轮学习 (q_swap, q_theft)；攻击模式 attack_mode ∈ {none, swap, theft, both}；身份审计（identity）/ 长度审计（length，`TokenLengthAuditor`）/ 两者 | `results/token_theft.{md,json}` |
| **J** 联合目标（joint objective，**v4 主表 headline**） | 10 个策略在 swap+theft 策略卖方下按 J 排名，(λ, μ) 敏感性，等成本视图（equal-cost view）；原准确率表作为附录 | `results/joint_objective.{md,json}`；`results/baselines.md` 增加 J 列 |

```bash
PY=/workspace/tmvenv/bin/python
$PY run_experiments.py                         # C, I, T, D, A, J, F, B 全部（缓存命中约 80 秒）
$PY run_experiments.py --only I T J            # 只跑 v4 部分（约 45 秒）
$PY -m pytest -q                               # 63 个测试（39 个 v2/v3 + 12 个 v4 + 12 个 v5），约 1.8 秒
$PY run_experiments.py --only F                # 只跑 v5 反馈消融（约 8 秒）
```

### 联合目标（Joint objective）

**J = accuracy − λ · compliance_violation_rate − μ · fraud_share**，默认 **λ = 1.0，μ = 0.5**（`market.joint`），敏感性 (λ, μ) ∈ {(1, 0.5), (0.5, 0.25), (2, 1), (1, 0)}。

- accuracy = 任务准确率（最终答案 == gold；无答案算错）；
- compliance_violation_rate = 合规违规数 / **任务数**（per task，与 accuracy 同分母）；
- fraud_share = 被攻击的购买 / **购买数**（per purchase）；被攻击 = 模型替换（actual_model ≠ claimed_model）**或** token 盗刷（billed_tokens > actual_tokens，即 attack_mode ∈ {swap, theft, both}）。

**主基线是 PILOT + 合规过滤（`pilot_compliant`），比较 J 而不是原始准确率。** 结果（swap+theft 学习型卖方，预算 ×2，3 seeds，`results/joint_objective.md`）：

| 排名 | 策略 | J | 准确率 | 违规率 | 欺诈占比 |
|---|---|---|---|---|---|
| 1 | stageroute_compliant | 0.811 | 0.822 | 0 | 0.023 |
| 2 | **pilot_compliant（主基线）** | 0.789 | 0.811 | 0 | 0.045 |
| 3 | **audited_compliance_cascade（D3，我们的）** | 0.766 | 0.817 | 0 | 0.101 |
| 4–5 | stageroute / pilot（无合规过滤） | 0.735 / 0.697 | 0.868 / 0.853 | 0.128 / 0.137 | 0.011 / 0.040 |

**诚实结论（honest finding）**：在默认操作点，D3 的准确率略高于 PILOT+合规，但 J 落后 0.022。原因是残余欺诈占比 0.10：
D3 把学习型卖方的 q_swap / q_theft 压到约 0.08，但 ε 探索使攻击无法降到 0，而 D3 的级联仍会向 seller_sg 购买。
PILOT/StageRoute 则使用购买后的**真实正确性（神谕反馈 oracle feedback）**，学会绕开被攻击卖方。
在 (λ, μ) = (1, 0)（不计欺诈）下 D3 排第 2，高于 PILOT+合规。等成本视图中，D3 只有在更高预算（成本/任务 ≈ 0.0275）时
J 才达到 0.80–0.81，超过 PILOT+合规能达到的最高值 0.789（PILOT 在约 0.0235 处饱和，不会花更多）；
在相同的较低成本下 PILOT+合规更好。原始准确率表保留为附录，未删减任何内容。

### 不完美检测（Imperfect detection, I）

- `IdentityCheckDetector`：以概率 d 检出替换；**漏检率 / 假阴性率 = 1 − d**（`miss_rate`）；**假阳性率 = 0**（`false_positive_rate`，诚实答案永不被标记）。
- 解析阈值 **a\*(d) = saving / (d · P)**，对 d 单调递减：d 减半，所需审计率加倍；d → 0 时 a\* → ∞（测试覆盖）。
- 结果：10 个 (P, d) 组合中，7 个的经验阈值恰好落在解析 a\* 之上的第一个网格点；另外 3 个晚一个网格点，都发生在 a 紧贴 a\* 处（收益 ≈ 0）。
  例：P = 0.1、d = 0.3 时 a\* = 0.33，a ≤ 0.3 时学到的 q 仍为 0.96。

### Token 盗刷（Token theft, T）

- **攻击**：卖方宣称长链/高投入生成，按 `billed_token_policy` 计费：`claimed_mean`（按宣称模型广告的平均 token 数，默认）或
  `inflated_factor`（× 完整长度，默认 2.0）；实际只生成 `theft_max_new_tokens`（默认 48）个 token。
  **买方按计费 token（billed）付款，卖方按实际 token（actual）承担成本**。
  对真实 Qwen 输出，盗刷是**对缓存的真实输出按字符比例截断**并重新解析答案（不重新生成）；截断后的答案几乎都错。
  mock 卖方则模拟截断：正确答案以 max_tokens/tokens 的概率保留。
- **攻击选择**：`AttackStrategy` 每轮在 {0, 0.1, …, 1}² 上选 (q_swap, q_theft)，用 ε-greedy / Hedge 基于自身实际利润学习；每笔独立抽 swap 与 theft，
  得到 attack_mode ∈ {none, swap, theft, both}。`SwapStrategy` 保留为向后兼容的薄封装（theft 关闭，随机抽样与 v3 完全相同）。
  解析收益：theft_saving = (price·E[billed − full] + cost·E[full − actual]) / 1000 ≈ 0.0113（替换为 0.0100），阈值 a\*_theft = theft_saving / (d_length · P)。
- **长度审计 `TokenLengthAuditor`**：当 billed > actual·(1 + tol)（`length_audit_tol` = 0.1）或 billed − actual > abs_gap 时标记，检测概率 d_length（漏检率 1 − d_length）；
  诚实计费永不误报。**这是模拟审计（SIMULATED）**：真实买方通常看不到隐藏的推理 token。
  可选 `length_audit_reference: true`：与宣称模型在同一 prompt 上**缓存的真实贪心生成长度**交叉核对（真实信号，对替换答案可能误报）。
- 被任一检查抓到即罚没一次 P（两项同时命中也只罚一次）。
- **结果（a = 0.1，d = 0.9/0.9，P = 0.5）：每种攻击都需要对应的审计**：

| 攻击 | 无审计 | 仅身份 | 仅长度 | 身份 + 长度 |
|---|---|---|---|---|
| swap-only | ✗ | ✓ | ✗ | ✓ |
| theft-only | ✗ | ✗ | ✓ | ✓ |
| both | ✗ | ✗ | ✗ | ✓ |

  只做身份审计时，组合攻击者停止替换但继续盗刷（q_theft 0.97，买方准确率 0.18）；两种审计都做时准确率回到 0.83。
  不审计时，inflated_factor = 2 的盗刷让买方多付 31.5（合成 USD），准确率 0.17。

### 降级说明：推理 token 长度不确定性（demoted: reasoning-token length uncertainty）

期望 vs 实际成本日志（expected_cost / actual_cost / cost_overrun / budget_overrun）和长数学任务表（B）保留为**基础设施（infrastructure）
与负面发现（negative finding）**：逐笔超支在长输出下可以很大，但正常预算下预算违规 ≈ 0，只有紧预算时才会约束。
**这一点不再作为研究贡献（not a contribution claim）。**

### 日志字段（schema v4）

`billed_tokens`（计费 token）、`actual_tokens`（实际生成 token，= `reasoning_tokens`）、`token_inflation`（= billed/actual）、
`attack_mode`（none|swap|theft|both）、`theft_prob`（卖方当前 q_theft）、`audit_type`（none|identity|length|both）、
`swap_detected` / `theft_detected`（对应检查未运行时为 null）、`detect_prob_identity` / `detect_prob_length`（买方审计制度的 d；该检查不在制度内时为 null）。
`cost` = price × **billed_tokens** / 1000。

### 配置（`fraud:` / `market:`）

`fraud.detect_prob`（身份 d）、`detect_prob_length`、`attack_modes_enabled: [swap]`（默认 = v3；`[swap, theft]`、`[theft]`、`[]` = 诚实）、
`billed_token_policy: claimed_mean | inflated_factor`、`inflated_factor`、`theft_max_new_tokens`、`length_audit_tol`、`length_audit_abs_gap`、
`length_audit_reference`、`q_theft_static`；`market.audit.types`（非 D3 策略，默认 `[identity]`）、`market.audited.audit_types`
（D3，默认 `[identity, length]`）、`market.audited.theft_quality_factor`、`market.joint: {lambda, mu}`。
v4 扫描在 `configs/experiments.yaml` 的 `experiments.I / T / J`。

### 真实 vs 模拟（v4）

**真实**：Qwen 输出、正确性、token 数，以及盗刷截断所依据的缓存输出和可选的参考长度交叉核对。
**模拟**：两种审计与检测（身份 d、长度 d_length、漏检率 1 − d、零假阳性）、罚金、卖方学习与攻击选择、mock 截断模型、价格/成本。

## v3 新增（v3 additions）概览

v2 的行为、默认命令与测试保持不变（默认配置下 `run_sim.py` 的结果与 v2 逐项一致）。v3 新增：

| 部分 | 内容 | 输出 |
|---|---|---|
| **C** 策略性模型替换卖方（strategic model-swap seller） | seller_sg 每轮（epoch）选择替换概率 q；买方按审计率（audit_rate）审计，检测概率 d，罚没押金（penalty / stake slash）P，可选下架 k 轮（reputation loss） | `results/fraud_audit_threshold.{md,json,png}` |
| **D** 基线（baselines） | PILOT 式 LinUCB + ON-MCKP ZCL、StageRoute 式每查询 LP 路由（各有无合规过滤两版），与 v2 策略及**我们的** `audited_compliance_cascade`（D3）对比 | `results/baselines.{md,json}` |
| **A** 准确率-成本曲线（accuracy-vs-cost curves） | 所有策略 × 预算倍数 / 策略旋钮扫描，等成本准确率（accuracy at equal cost）与帕累托前沿（Pareto frontier） | `results/cost_curves.{md,json,png}` |
| **B** 长推理任务（long reasoning tasks） | 48 道真实题（28 道 GSM8K 最难题 + 20 道 MATH-500 整数答案 L≥3），两个 Qwen 模型真实输出；长输出下的期望/实际成本与预算超支 | `results/long_math.{md,json}`、`results/long_math{,_tight}/summary.md` |
| 汇总 | 以上关键表 + "What is real vs simulated" | `results/experiments_summary.md` |

```bash
PY=/workspace/tmvenv/bin/python
$PY run_sim.py --config configs/default.yaml          # v2 默认仿真（缓存命中 < 1 秒）
$PY run_experiments.py                                # C、D、A、B（B 需长任务缓存）；缓存命中约 25 秒
$PY run_experiments.py --only C D --backend-override mock --seeds 0   # 全 mock 快速版（约 2 秒）
$PY run_sim.py --config configs/long_math.yaml        # 在长任务池上运行市场
$PY run_sim.py --config configs/long_math.yaml --precompute-only     # 长任务预计算（本机 818 秒）
$PY scripts/build_long_tasks.py                       # 从 data/raw 重建 data/long_tasks.jsonl（确定性）
$PY -m pytest -q                                      # 63 个测试（v5），全部 mock / 假 runner，约 1.8 秒
```

配置：`configs/default.yaml`（新增 `fraud:`、`market.audit / audited / pilot / stageroute / budget_multiplier`、
`task_pool.kind`、`backends.local_hf.long_*`）；`configs/experiments.yaml` 与 `configs/long_math.yaml` 通过
`extends: default.yaml` 继承（深度合并 deep merge，列表整体替换；`tokenmarket/config.py`）。
新模块：`tokenmarket/strategic.py`（C 与审计/信任模型）、`tokenmarket/baselines.py`（D1/D2）、
`tokenmarket/experiments.py`（A/B/C/D 实验与报告）、`run_experiments.py`。

### 交易日志新增字段（schema v3）

`audited`（本笔是否被审计）、`audit_cost`（审计费，计入买方预算）、`swap_detected`（审计结果；未审计为 null）、
`swap_prob`（卖方当前 q；诚实卖方 0；unfilled 为 null）。`actual_model` = 本笔**实际服务**的模型（策略卖方逐笔变化）。
`seller_profit` 已扣除被罚没的押金。

### C：策略性替换卖方与审计阈值

- seller_sg 宣称 1.5B；以概率 q 服务 0.5B（成本 0.05/1K），否则服务 1.5B（成本 0.12/1K）。
  `fraud.strategy`：`static`（v2 行为，恒替换，默认）| `analytic` | `logit` | `learning`（实验使用）。
- **解析最优反应（analytic best response）**：每笔替换期望收益 = cost_saving − a·d·(P + R)，
  cost_saving = cost_gap × 宣称模型平均 token / 1000 ≈ 0.07 × 142.3 / 1000 = 0.00996；q* = 1[收益 > 0]，
  阈值 **a\* = cost_saving / (d·P)**。
- **学习型卖方（learning seller）**：不知道 a、d、P，只用自己**实际实现的利润**（含被罚没的押金）——
  对 q 网格 {0, 0.1, …, 1} 做 ε-greedy（默认，ε=0.1）或 Hedge，利用“期望利润对 q 线性”从替换/诚实两类购买的利润均值估计每个 q 的收益。
- **审计/检测为模拟（simulated）**：身份核验以概率 d 检出替换（漏检率 / 假阴性率 1−d，v4 实验 I 扫描 d），诚实答案不会误报（假阳性 = 0）；`TokenFingerprintDetector` 只是桩（stub）。
  罚金从卖方押金扣除，**不退给买方**（对买方保守）。审计费 `market.audit.cost`（默认 0.004/次）计入买方预算；
  只在剩余预算足够时审计，因此审计本身不会造成预算超支。
- 实验：买方策略 `single_best_compliant`（把大部分需求送给欺诈卖方），a ∈ {0,…,0.5} × P ∈ {0.02, 0.1, 0.5}，
  960 任务 / 96 轮 × 3 seeds。**结果：三个罚金水平下，经验阈值（学到的 q < 0.1 的最小网格审计率）都落在解析 a\* 之上的第一个网格点**
  （P=0.1：a\*=0.111 → 经验 0.2；P=0.5：a\*=0.022 → 经验 0.05；P=0.02：a\*=0.55 超出网格，始终替换）。
  在 a 恰好接近 a\* 的点（收益≈0）学习结果在 seeds 间分化。

### D：基线（我们的简化复现，our simplified reimplementations）

| policy | 论文 | 我们的简化 / 与论文的差别 |
|---|---|---|
| `pilot`, `pilot_compliant` | PILOT（Panda et al., arXiv:2508.21141, *Adaptive LLM Routing Under Budget Constraints*） | LinUCB，臂 = 卖方；上下文 = 难度 one-hot、任务类型/来源 one-hot、log 提示长度、偏置（论文用查询嵌入 query embeddings）；“偏好先验（preference prior）” = **宣称模型声誉**：A=λI，b=λθ_prior；奖励 = 购买后观察到的正确性（与论文一样信任观测结果）；成本策略 ON-MCKP ZCL：合格条件 est_cost ≤ est_reward / ((UB·e/LB)^z·(LB/e))，z = 当前预算箱使用率，预算分箱 + 结转（spillover），无合格臂时退化为 B_left/Q_left；取 UCB 最高的合格臂；一个 LinUCB 由所有买方共享，预算按买方 |
| `stageroute`, `stageroute_compliant` | StageRoute（Li & Li, arXiv:2506.17254, *Near-Optimal Online Deployment and Routing for Streaming LLMs*） | 只实现每查询路由 LP：max Σ μᵁ p s.t. Σ cᴸ p ≤ b = B/T, Σp=1, 0≤p≤α（α = 卖方容量份额），按 p 抽样；f_rad(v,n)=√(γv/n)+γ/n；**跳过分阶段部署 MIP**（只有 3 个固定卖方）；LP 用顶点枚举精确求解（无求解器依赖） |
| `audited_compliance_cascade`（**D3，我们的**） | — | 硬合规过滤 + 预算 + v2 级联，**外加**按 `market.audited.audit_rate`（默认 0.1）审计；每卖方信任模型：检出后路由质量从宣称模型降为 (1−q̂)·rep(宣称)+q̂·rep(审计揭示的实际模型)，q̂ = 检出数/(审计数·d)（平滑）；被检出即罚没押金 |

两个文献基线都**没有**审计成本、策略性卖方模型和合规过滤（`_compliant` 变体加上硬过滤以公平比较；无过滤版本走 audit_only 网关，违规被计数）。
**主要发现（strategic seller, P=0.25, d=0.9，3 seeds，见 `results/baselines.md`）**：
- 非审计策略面对的 a=0，卖方学到 q≈0.95；D3（a=0.1 > a\*≈0.044）把 q 压到 ≈0.13，欺诈服务占比从 v2 级联的 0.30 降到 0.04，
  准确率 0.811 vs 级联 0.768，总成本（含审计费 0.23）更低。
- PILOT 式基线准确率最高（0.883 / 带过滤 0.856），因为它**使用购买后的真实正确性作为反馈**——在真实市场中买方通常没有 gold
  （有 gold 就不必买答案），这是它的“神谕反馈（oracle feedback）”优势；无过滤版本有 ~78 次合规违规。等成本比较见 A。

### A：准确率-成本曲线

`configs/experiments.yaml: experiments.A`：预算倍数 {0.2,…,5.0} × {single_cheapest, single_best, cascade, PILOT(两版), StageRoute(两版), D3}，
级联置信阈值 {0.1,…,0.95}、vote k=1..3（并各自扫描预算）、D3 审计率 {0.02,…,0.3}；共 102 个点 × 3 seeds。
成本 = 每任务平均成本**含审计费**。`results/cost_curves.md` 给出所有点（mean ± std）、等成本准确率（各族帕累托包络线性插值）与全局帕累托前沿；
`results/cost_curves.png` 为图（matplotlib 已装入 venv）。

### B：长推理任务

- 子集：`data/long_tasks.jsonl`（`scripts/build_long_tasks.py`，seed 2024）：GSM8K 测试集按参考解步数/长度排序取前 84 再抽 28；
  MATH-500 取答案匹配 `^-?\d+$` 且 level ≥ 3 的题抽 20。记录 source、index/id、level、gold。市场中难度记为 4（GSM8K-hard）/ 5（MATH-500）。
- `task_pool.kind: synthetic | long_math | mixed`；`configs/long_math.yaml` 在长任务池上跑市场（144 任务/run，预算 ×3）。
- 长任务 prompt：逐步求解并以 `Answer: <integer>` 结尾；缓存键方案不变（模型, sha256(prompt), max_new_tokens）。
- **max_new_tokens = 512（目标 768 已降低）**：基准测试（benchmark）显示 fp32 下 0.5B 一个 16 题批次 768 token 需 146–618 秒，
  且 1.5B fp32（≈6.2 GB）超出本机可用内存；改用 **bf16**（CPU 有 AMX/AVX512-bf16）后 1.5B 约 0.52 s/step，768 预计约 30 分钟 > 25 分钟预算，
  因此按规则降到 512。实际预计算 818 秒（0.5B 149 秒，1.5B 669 秒）。合成任务池仍是 fp32（v2 缓存不变）；缓存行记录 `dtype` 与 `source`。
- 实测（`results/long_math.md`）：1.5B 准确率 0.438（GSM8K-hard 0.536，MATH-500 0.300），0.5B 0.146；token 均值约 414–425 ± 90，
  p95 = max = 512，截断率 29% / 42%（两个模型大多用 `\boxed{}` 而非 `Answer:`，解析器回退到最后一个数字）。
- **C2(d) 成本不确定性（v4：仅作基础设施 / 负面发现，不是贡献点）**：期望成本按宣称模型平均 token 计，长输出下逐笔相对超支（relative overrun）p95 达 +120%–150%，最大 +219%；
  但正常预算（×3）下**预算违规几乎为 0**（vote_k 1 次）——因为只有期望成本 ≤ 剩余预算才购买，且单笔成本相对预算很小，
  只有预算即将耗尽的那一两笔可能超支。**紧预算变体（×0.5）**下预算真正约束，每个策略出现 2–10 次预算违规（3 seeds 合计），
  最大超支约 0.018 USD（合成单位）。

### 真实 vs 模拟（What is real vs simulated）

- **真实**：Qwen2.5-1.5B / 0.5B-Instruct 的输出（本地 CPU 推理并缓存）、与 gold 比对的正确性、推理 token 数、CPU 生成时间；GSM8K / MATH-500 题目与答案。
- **模拟**：价格、服务成本与成本差、延迟噪声与通道惩罚/费用、辖区与（简化的，非法律意见）合规规则、买方/预算/敏感度、
  审计与替换检测、罚金/押金罚没/下架、卖方学习规则、mock 卖方（seller_br）及其置信度。

### 数据与许可（Data & licences）

GSM8K（MIT, Copyright (c) 2021 OpenAI）与 MATH-500 / PRM800K（MIT, Copyright (c) 2023 OpenAI），详见 `LICENSES/DATA_LICENSES.md`。
原始测试集 `data/raw/*.jsonl`（约 1.2 MB）**直接提交入库**，以便确定性地重建子集；`data/long_tasks.jsonl` 与 `cache/llm_outputs.jsonl`（含 2×48 条长任务输出）也入库。
实验交易日志 `results/experiments/*.jsonl` 与 `results/long_math*/transactions.jsonl` 较大，不入 git。

## 研究问题 C2（Research question）

**在硬性合规约束（hard compliance constraints）与预算约束（budget constraint）下，买方如何对多个模型做组合采购（portfolio purchasing）？**

- (a) **数据出境规则是硬约束**：不合规的卖方在购买**之前**被过滤掉（filtered），而不是加罚分（never just penalized）。
  合规检查使用已有的数据驱动规则引擎（rule engine：CN PIPL/DSL、SG PDPA、BR LGPD）。
- (b) **买方预算约束**：若一笔购买的**期望成本（expected cost）**超过剩余预算，则不购买；同时记录实际支出（realised spend）。
- (c) **按任务购买模型组合**（不仅是单卖方路由）：级联（cascade）与投票（vote）。
- (d) *基础设施（infrastructure），v4 起不再是贡献点*：按每千推理 token 计价；购买前按卖方宣称模型的平均 token 数
  计算 expected_cost，购买后按实际 token 数计算 actual_cost，记录成本超支（cost_overrun）与预算超支（budget_overrun）。
  负面发现：正常预算下预算违规 ≈ 0，只在紧预算下约束。
- (e) **v4：不完美审计下的策略性欺诈**（模型替换 + token 盗刷），以联合目标 J 评估（见上文 v4）。
- 路由使用的质量估计（estimated quality）= **卖方宣称模型（claimed model）的声誉**，因此模型替换欺诈卖方会欺骗基于质量的路由
  —— 这把 C2 与 B2（欺诈检测）联系起来。

## 卖方（Sellers，默认 3 个）

| id | 辖区 | 后端 backend | claimed_model | actual_model | 价格/1K token | 成本/1K | 说明 |
|---|---|---|---|---|---|---|---|
| seller_cn | CN | `local_hf`（真实） | Qwen/Qwen2.5-1.5B-Instruct | Qwen/Qwen2.5-1.5B-Instruct | 0.20 | 0.12 | 诚实卖方 |
| **seller_sg** | SG | `local_hf`（真实） | **Qwen/Qwen2.5-1.5B-Instruct** | **Qwen/Qwen2.5-0.5B-Instruct** | 0.18 | 0.05 | **模型替换欺诈（model-swap fraud）**：宣称 1.5B，实际跑 0.5B；价格略低于 seller_cn |
| seller_br | BR | `mock`（模拟） | sim-fast-mock | sim-fast-mock | 0.06 | 0.03 | 快速/便宜的模拟模型 |

- 每个卖方的 `backend` 可选 `local_hf | mock | real`。真实卖方的质量差异**完全来自模型实际输出与 gold 的比对**，不是预设值。
- 每笔交易都记录 `claimed_model` 与 `actual_model`（供 B2 检测研究）。
- 实测准确率见 `results/model_accuracy.md`（例如本机：1.5B 总体 0.925，0.5B 总体 0.662）。

## 快速开始（How to run）

```bash
PY=/workspace/tmvenv/bin/python      # 需要 torch(CPU) + transformers + pyyaml + pytest
$PY run_sim.py --config configs/default.yaml                     # 首次: 预计算(precompute) 两个模型 × 80 题（本机约 8 分钟），之后 < 1 秒
$PY run_sim.py --config configs/default.yaml --precompute-only   # 只做预计算，填充缓存
$PY run_sim.py --config configs/default.yaml --backend-override mock   # 所有卖方用 mock：无需 torch，CI/测试用
$PY run_sim.py --config configs/default.yaml --auction-format first_price
$PY -m pytest -q                                                 # 测试全部使用 mock override，不加载模型，< 1 秒
```

`transformers`/`torch` 为**懒加载（lazy import）**：mock-only 运行不需要安装 torch（有测试保证）。

输出（outputs）：
- `results/transactions.jsonl`：统一交易日志（不入 git）。
- `results/summary.md` / `results/summary.json`：C2 对比表、机制对比表等，mean ± std over 3 seeds。
- `results/model_accuracy.md`：本地模型实测准确率（按难度/总体）、推理 token 均值/标准差、生成耗时。
- `cache/llm_outputs.jsonl`：模型输出缓存（入 git，便于快速重跑）。

## 预计算与缓存（Precompute & output cache）

1. **固定任务池（fixed task pool）**：80 道短推理题（算术 arithmetic、应用题 word problem、数列 sequence、简单逻辑 logic），
   难度 1–3，整数 gold。任务池只由 `task_pool.task_seed` 决定，**与运行 seed 无关**，因此缓存总能命中。
2. **Prompt**：要求模型简短推理，并以 `Answer: <number>` 结尾；chat template，贪心解码（greedy），fp32，左填充（left padding），
   批量生成（batch 16），`torch.set_num_threads(8)`，`max_new_tokens=256`。
3. **预计算阶段**：对每个**不同的实际本地模型（distinct actual local model）**在整个任务池上跑一次；**一次只加载一个模型**，
   用完 `del + gc` 释放再加载下一个。批次按难度/题长排序（一个 batch 的耗时取决于其中最长的生成）。
4. **缓存键（cache key）** = `(model_name, sha256(prompt), max_new_tokens)`；每行保存 raw text、解析答案 parsed_answer、
   是否显式 `Answer:`、correct、reasoning_tokens（实际生成 token 数，不含 EOS/padding）、gen_time_s 等。
   改 prompt 或 max_new_tokens 会自动失效并重新计算缺失项。任务池中有 3 道题文本重复（共用同一缓存键），所以缓存为 2 × 77 = 154 行。
   本机实测：首次冷启动 `run_sim.py` 总耗时 9 分 39 秒（预计算 577 秒：0.5B 361 秒，1.5B 216 秒），缓存命中后重跑约 0.6 秒。
5. **答案解析（robust parser）**：取最后一个 `Answer:` 后的数字（容忍 `**`、`$`、`\(`、`\boxed{` 等修饰），否则取全文最后一个数字。
6. **seed 的作用**：seed 改变市场动态 —— 每次运行从任务池中按 seed 抽样/打乱（240 个任务实例 = 3 个独立排列），
   以及买方分配、数据敏感度、同意标记、拍卖报价、延迟噪声、mock 卖方答案；真实模型输出对同一题是确定的。
7. **真实卖方延迟（latency）** = `latency.mean_ms`（辖区/网络开销） + 实测 `gen_time_s × 1000 × latency_scale` + N(0, `std_ms`)
   + 网关通道延迟惩罚。`gen_time_s` 是批次墙钟时间按生成 token 数分摊到每题的份额（CPU 时间，`latency_scale` 可设 0.1 模拟 GPU）。

## 采购策略（Policies, `tokenmarket/portfolio.py`）

所有策略先按买方 `allowed_jurisdictions`（买方偏好）与卖方本轮剩余容量（capacity）过滤。

| policy | 合规 | 行为 |
|---|---|---|
| `single_cheapest_compliant` | 硬过滤 | 合规卖方中期望成本最低者 |
| `single_best_compliant` | 硬过滤 | 合规卖方中估计质量（宣称模型声誉）最高者，平局取更便宜 → 会被 seller_sg 欺骗 |
| `cascade_compliant` | 硬过滤 | 先买最便宜的合规卖方；若置信度 < 阈值（0.7）则升级（escalate）到**估计质量 ≥ 当前**的未购卖方中最便宜者；直到置信、卖方耗尽、预算不足或达到 max_steps |
| `vote_k_compliant` | 硬过滤 | 按估计质量取前 k=3 个合规卖方各买一次，多数投票（majority vote）；平局取估计质量更高卖方的答案；预算不足的那一笔跳过 |
| `compliance_unaware_cheapest` | **忽略规则（基线 baseline）** | 不做合规过滤，选最便宜者；其流量经过**审计模式网关（audit_only）**：违规流量放行（status=allowed）但标记 `violation=true` 与 `rule_id`，用来统计"没有硬约束会怎样" |

**置信度信号（confidence signal）**：
- 真实模型（local_hf）：免费、可缓存的**答案格式/自洽代理（answer-format / self-consistency proxy）**，不额外调用模型：
  无可解析数字 0.0；没有显式 `Answer:` 行或生成被 max_new_tokens 截断 0.2；多个 `Answer:` 值互相矛盾 0.4；
  显式答案但推理过程中从未出现该数值 0.6；显式、一致、且在推理中推导出 0.9。
- mock：带噪声的弱信息置信度 N(0.75 | 0.45, 0.15)（答对 | 答错），截断到 [0,1]。

**撮合机制（mechanisms）**：C2 策略对比默认在**固定挂牌价（posted price）**下运行；单卖方策略另外在**密封报价反向拍卖
（sealed-bid second-price scoring auction）**下运行（报价 = 成本 × U(1.1,1.8)，score = bid / quality，best 策略用估计质量加权，
其余 quality=1；二价：赢家价格使其评分与第二名持平，以保留价封顶）。`--auction-format first_price` 可切换一价。

## 合规规则（Compliance rules — 简化模拟，非法律意见）

规则写在 `configs/default.yaml` 的 `compliance.rules`，按顺序评估，仅作用于跨境流（买方辖区 ≠ 卖方辖区）。

| rule_id | 来源 | 敏感度 | 放行条件（allow_if） | 含义（简化） |
|---|---|---|---|---|
| GEN-PUBLIC | ANY | public | 无条件 | 公开数据可流向任何辖区 |
| CN-DSL-31 | CN | important_data | 卖方有 `cn_security_assessment` | 重要数据出境须安全评估（默认无卖方具备 → 不可出境） |
| CN-PIPL-40 | CN | sensitive_personal | 卖方有 `cn_security_assessment` | 敏感个人信息出境须安全评估 |
| CN-PIPL-38 | CN | personal | 安全评估 / 标准合同 / 认证 之一 | 个人信息出境须合法机制 |
| SG-PDPA-26 | SG | personal, sensitive_personal | 目的地在充分性名单（虚构 `[BR]`）或卖方有 `sg_contractual_safeguards` | 转移限制义务 |
| BR-LGPD-33-VIII | BR | sensitive_personal | 任务带 `specific_consent` | 敏感数据跨境须特定同意（简化） |
| BR-LGPD-33 | BR | personal, sensitive_personal | 充分性 / 卖方 `br_scc` / 特定同意 | 国际传输的合法基础 |

网关（gateway）有两种模式：`enforce`（硬约束策略使用；违规即拦截 blocked）与 `audit_only`（基线使用；违规放行但记录）。
每笔放行流量还会被规则引擎独立复核（post-hoc audit）。

## 交易日志 Schema（Unified JSONL log, `tokenmarket/logging_schema.py`）

**每笔交易一行**：交易 = 一次对单个卖方的购买（allowed 或 blocked）；级联/投票中的**每一次卖方购买都是单独一行**
（`portfolio_step` = 0,1,2…）。没有发生任何购买的任务写一行 `unfilled`。
**每个任务的最后一行 `final=true`**，携带组合的最终决策 `final_answer` / `final_correct`；其余行 `final=false` 且这两个字段为 null。
同一任务各行的 `buyer_surplus` 求和 = 该任务的买方剩余（答对价值记在 final 行上）。写入前强制校验。

| 字段 | 说明 |
|---|---|
| ts, round, run_id, mechanism, policy, seed | 运行标识 `机制__策略__seedN` |
| buyer_id, buyer_jurisdiction | 买方 |
| task_id, pool_task_id, portfolio_step | 任务实例 id（`t<k>_<池 id>`）、任务池 id、组合内购买序号 |
| task_type, difficulty, sensitivity | 任务属性 |
| seller_id, seller_jurisdiction, claimed_model, actual_model, backend | 卖方；backend = local_hf / mock / real（unfilled 时为 null） |
| cross_border, price_per_1k, reasoning_tokens | 是否跨境、成交价（每千推理 token）、实际推理 token |
| cost, fee | 付给卖方 = price × billed_tokens/1000（v4：诚实时 billed = 实际 token）；网关通道费 |
| expected_cost | 购买前：price × 宣称模型平均 token/1000 × (1+fee_rate) |
| actual_cost, cost_overrun | 实际支出 = cost + fee；actual − expected |
| budget_remaining, budget_overrun | 本行之后的剩余预算；实际累计支出是否超过预算 |
| latency_ms | 卖方延迟（见上） + 跨境惩罚 |
| answer, gold, correct, confidence | 本次购买的答案 / 标准答案 / 是否正确 / 置信度 |
| status | `allowed` / `blocked`（合规拦截）/ `unfilled`（市场原因：`MKT-BUDGET-EXHAUSTED`、`MKT-NO-COMPLIANT-SELLER`、`MKT-NO-CAPACITY`…） |
| violation, rule_id | 违规流量是否通过（仅 audit_only 可能为 true）；blocked/违规时为规则 ID，unfilled 时为 MKT-* 原因 |
| final, final_answer, final_correct | 任务最终决策（仅 final 行） |
| buyer_surplus, seller_profit, verification_status | 买方剩余 / 卖方利润 / v2 恒为 `unverified` |

## 指标定义（Metrics, `results/summary.md`）

- **task accuracy**：最终组合答案 == gold 的任务占比（无答案的任务算错）。
- **total cost / mean cost per task**：Σ actual_cost（含通道费）/ 任务数。
- **expected vs actual cost gap**：Σ(actual_cost − expected_cost)，及相对 Σ expected 的比例。
- **budget violations**：购买后实际累计支出超出预算的购买次数（budget_overrun=true），及占购买数的比率。
  由于只有 expected_cost ≤ 剩余预算才购买，超支只可能来自 token 长度不确定性。
- **compliance violations**：违反规则却实际跨境的购买数（violation=true）。硬约束策略必须为 0；基线在 audit_only 下计数。
- **blocked/filtered**：被硬合规过滤掉的卖方候选数 + 网关拦截次数。
- **cross-border share / fraud-seller share**：跨境购买占比 / 由模型替换卖方服务的购买占比。
- **buyer surplus**：Σ value_per_correct × final_correct − Σ actual_cost；**seller profit**：收入 − 实际模型服务成本。
- 另有：机制对比表、各卖方实际准确率与欺诈准确率差（fraud acc gap = 宣称模型声誉 − 实际准确率）、各买方剩余/预算使用率、
  按规则统计的违规与过滤、级联/投票停止原因、路由所用声誉（实测 measured 或配置先验 config_prior）。

## 模块（Modules）

| 文件 | 作用 |
|---|---|
| `tokenmarket/tasks.py` | 固定任务池 `build_task_pool`、按 seed 抽样 `sample_run_tasks`（v1 的 `generate_stream` 保留） |
| `tokenmarket/backends.py` | `MockLLM`、`LocalHFRunner`（批量生成）、`CachedLocalBackend`（仿真时从缓存服务）、`RealLLMBackend`（OpenAI 兼容接口）、答案解析与置信度 |
| `tokenmarket/cache.py` | 输出缓存 `OutputCache` |
| `tokenmarket/precompute.py` | 预计算阶段、模型实测统计、`model_accuracy.md` |
| `tokenmarket/portfolio.py` | C2 组合采购策略、多数投票 |
| `tokenmarket/matching.py` | 候选卖方过滤（硬约束）、密封报价拍卖 |
| `tokenmarket/sellers.py` / `buyers.py` | 卖方（含 backend）与声誉 `Reputation`；买方（预算） |
| `tokenmarket/compliance.py` / `gateway.py` | 规则引擎；跨境网关（enforce / audit_only、通道费与延迟） |
| `tokenmarket/logging_schema.py` / `metrics.py` / `sim.py` | 日志 schema 与校验；指标；仿真主循环 |
| `tokenmarket/verification.py` | 验证与结算接口（B1 桩） |
| `tokenmarket/strategic.py` | v3：策略性替换卖方（analytic / logit / learning）、模拟身份核验、D3 信任模型；v4：`AttackStrategy`（swap + theft）、`TokenLengthAuditor`、漏检率 |
| `tokenmarket/baselines.py` | v3：PILOT 式（LinUCB + ZCL）与 StageRoute 式（每查询 LP）路由器 |
| `tokenmarket/experiments.py` / `run_experiments.py` | v3：A/B/C/D 实验与报告；v4：I（不完美检测）、T（token 盗刷）、J（联合目标）；v5：F（延迟/稀疏反馈消融）|
| `tokenmarket/config.py` | v3：`extends:` 配置继承 |
| `tokenmarket/feedback.py` | v5：`FeedbackBuffer`（延迟 L / 揭示概率 π，FIFO 交付，回合末冲刷）、`FeedbackRouter`（成本即时、标签经缓冲）、`feedback_params` |

## 局限（Limitations）

- **真实 API（real APIs）只有接口**：`RealLLMBackend`（OpenAI 兼容，key 从环境变量读）未在 CI 测试，未处理限流/重试/计费对账。
- **B1 验证为桩（stubs）**：TEE 远程证明（attestation）、水印/指纹（watermark / fingerprint）、token 计数验证均未实现；
  `TrustingVerifier` 信任卖方报告，因此平台本身无法发现 seller_sg 的模型替换（只有日志中的 actual_model 可供离线研究）。
- **合规规则高度简化，不是法律意见**：未建模数据量阈值、CIIO、豁免、再转移、本地化等。
- **小模型 + CPU**：0.5B/1.5B 在 80 道简单题上的准确率与 token 分布不代表大推理模型；gen time 为 CPU 批量摊销时间；
  同一题被重复抽到时真实模型输出相同（贪心 + 缓存），故 seed 间方差主要来自市场动态与 mock 卖方。
- 置信度代理较弱（基于格式与自洽），mock 置信度为合成噪声；v2 策略的声誉是静态的（v3 的 PILOT/StageRoute 在线学习，D3 只按审计更新）；卖方报价为随机加价，非策略性报价。
- v3：审计/检测是概率模拟，不是真实的模型指纹；PILOT/StageRoute 为简化复现且使用真实正确性作为反馈（神谕反馈）；
  长任务 max_new_tokens 受 CPU 限制为 512（截断率 29–42%）且用 bf16；mock 卖方在长任务上的 token 数按难度外推（期望成本偏差为合成结果）。
- v4：两种检测都是概率模拟（零假阳性是建模假设）；盗刷对真实输出的截断是按字符比例近似 token 截断，而非真实地用更小的 max_new_tokens 重新生成；
  攻击者在 (q_swap, q_theft) 上独立随机，罚金每笔最多一次；D3 对盗刷的路由折扣（theft_quality_factor = 0.5）是先验而非估计值；
  J 的权重 (λ, μ) 是规范性选择，结论对其敏感（见敏感性表）。
- v5：延迟以“任务步”计且为常数 L（无随机延迟分布）；揭示是独立伯努利（不依赖正确与否或卖方，非 missing-not-at-random）；
  卖方的学习规则不知道买方的反馈制度（它只对利润与罚金做出反应），因此 bandit 下的 q 主要由 bandit 的路由份额决定；
  480 个任务的短时域使中等延迟几乎无害，更长时域 / 更多卖方下的结论可能不同；D3 在所有制度下数值相同是设计使然（不使用标签）。
