# Token Market Benchmark

## 📖 概述

Token Market 是一个可复现的**纯虚拟跨境推理服务市场模拟器**（cross-border reasoning-token marketplace），用来生成交易记录，帮助研究者在相同条件下比较买方采购策略。平台采用挂牌报价和任务路由。研究重点是市场设计与评测协议。

**卖方模拟器。** 中国、新加坡和巴西既有买家也有卖家。德国、韩国、新西兰和加拿大只设卖家，用于测试交易准入、数据用途和故障转单时的处理地约束。七国共 94 家虚拟店，其中 82 家提供**真实运行的本地模型** Qwen2.5-Instruct（0.5B、1.5B、3B、7B），评测时复用模型预先生成的答案。其余 12 家使用模拟模型 MockLLM。同一型号可以由多家店以不同价格和合同出售。平台分别记录卖家承诺和实际交付的服务。

**买方评测平台。** 买家在预算内选择店铺、型号和服务档位，也可以放弃采购。下单前能看到题面、可交易报价、合同条款、历史成绩和已送达的核验回执。标准答案、卖家实际使用的型号和档位只供平台事后评分。评测覆盖四类推理短题、数学长题、六科选择题和可执行代码。

**下游任务 1 · 固定预算下的买方采购。** 单次采购开发榜使用 48 道数学长题，由 24 家 3B 店和 24 家 7B 店提供服务。每家店分别为 256、512 和 1,024 token 的输出上限报价。每题最多买一单，在两档预算和两种反馈条件下比较五种采购策略。主分数是**每百个原始任务中，买家拿到正确且按约提供档位的答案数**。未成交、答错或私下降档均计零，成交、支出和违约单数另列。

**未来更新。** 下游任务 2 为买家推荐，下游任务 3 为失信卖家检测。

平台可导出卖家、买家、订单、审计和场次汇总五类记录，详见[字段说明与示例](docs/DATA_SCHEMA.md)。

> ⚠️ **免责声明（Disclaimer）**：合规规则仅为**简化模拟（simplified simulation）**，条款编号只作标签使用，
> **不构成法律意见（NOT legal advice）**。价格、预算、通道费均为合成数据（synthetic）。默认不调用任何真实 API，不需要任何 API key。

买家有一笔预算，要买一批答案。下单前，他能看到报价、服务承诺和已经返回的质量记录；收到答案后，也只有一部分订单能及时验出对错。Token Market 用同一批订单比较不同市场规则，问两个问题：**卖家在这些规则下怎样报价和交付？买家最后花了多少钱，买到了多少份正确且履约的服务？**

**卖方**决定卖什么、收多少钱、怎样交付。**买方**在预算和准入限制下选店，决定要不要购买保护或核验。平台分别记录答案是否正确、服务是否履约、证明是否按时返回。

[更新记录](#-更新记录) · [安装](#-安装) · [快速开始](#-快速开始) · [卖方模拟器](#-卖方模拟器) · [买方评测平台](#-买方评测平台) · [下游任务](#下游任务) · [开发榜成绩](#单次采购开发榜) · [接入自己的策略](studies/tier_choice/buyer_board/README.md)

## 📦 安装

在仓库根目录创建虚拟环境并安装依赖。以下命令适用于 macOS 和 Linux，使用仓库依赖说明中的 Python 3.13。

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## 🚀 快速开始

从仓库根目录运行。使用缓存中的真实模型输出，无需下载模型或调用 API。

```bash
python studies/tier_choice/buyer_board/board.py
```

- **查看结果**　[开发榜](#单次采购开发榜)按每百个原始任务中答对且足档的份数排名。运行后可查看[汇总成绩](studies/tier_choice/buyer_board/summary.csv)、[逐场成绩](studies/tier_choice/buyer_board/markets.csv)和[逐任务记录](studies/tier_choice/buyer_board/orders.csv)。
- **测试自己的策略**　按[接口示例](studies/tier_choice/buyer_board/README.md)在 `board.py` 同目录创建 `mybuyer.py`。实现 `select(view)`，返回一个可见报价或 `None`。在仓库根目录运行 `python studies/tier_choice/buyer_board/board.py --policy mybuyer:select`。结果另存为 `custom_*.csv`。
- **了解其他任务**　买家推荐和失信卖家检测计划后续接入，见[下游任务](#下游任务)。

## 📅 更新记录

| 日期 | 主要更新 |
|:---:|---|
| 2026&#8209;12&#8209;05 | **卖方市场**将短题主配置中的 9 家策略店改为同模型换档位，补齐三种型号的 72 份真实 128 档输出。长题允许同型号、同档位的店分别报价，每型号设 0、1、3 或 6 家可降档店，比较固定降档、自主履约与声誉恢复。<br>**买方评测**加入独立题型历史、提前报价、难题选店和审计回执共享。单次采购开发榜比较五种策略。 |
| 2026&#8209;12&#8209;04 | **卖方市场**在 46 店配置中加入六条跨境验证线路。七国市场扩至 94 店，3B、7B 各 24 店。长题提供 256、512、1,024 token 三档。<br>**买方评测**覆盖六科选择题、数学长题和可执行代码，比较分科采购与档位履约。 |
| 2026&#8209;12&#8209;03 | 新增 Qwen2.5-3B-Instruct 和 Qwen2.5-7B-Instruct 两种模型规格，比较双模型长题采购、质量结算、送验选择、回执共享和加价的影响。加入按期证明保障、卖家模型身份核查和自主报价。 |
| 2026&#8209;12&#8209;01 | 比较卖家自选、平台合并和预先指定的历史披露窗口。 |
| 2026&#8209;11&#8209;30 | 题型质量分档、风险优先与随机相结合的抽查、供给冲击和质量指标分母核对。 |
| 2026&#8209;11&#8209;29 | 买家反馈、质量披露、失信卖家检测与卖家推荐评测。 |
| 2026&#8209;11&#8209;22<br>之前 | 基础市场、本地模型、采购与审计策略、延迟和稀疏反馈。 |

## 🏪 卖方模拟器

### **1. 店铺设计与国家分工**

| 店数 | 店铺怎样组成 | 可以检验什么 |
|:---:|---|---|
| **40** | **基础市场**。中国、新加坡、巴西共 40 店，提供 Qwen2.5-0.5B-Instruct、Qwen2.5-1.5B-Instruct 两种本地模型及模拟模型 MockLLM。诚实店 31 家，换模、截短多计费、难题换模各 3 家（历史配置）。 | 供给、报价与反馈变化时，买家能买到多少合格答案 |
| **94** | **七国市场**。新增 4 个卖方国家（德国、韩国、新西兰、加拿大）和 2 个模型规格（Qwen2.5-3B-Instruct、Qwen2.5-7B-Instruct），店铺从 40 家增至 94 家。 | 比较卖家能否被选中，以及下单后实际用途、执行地点和备用地点是否符合约定 |

**为什么增加这四个卖方国家？** 四国都提供 3B 和 7B 服务。买家可以在模型规格相同的条件下，比较哪些店有资格接单、哪些合同值得加钱，以及故障转单后卖家是否仍按约交付。

- **德国（2 店）检验市场准入。** 改变巴西买家向德国店下单的授权条件，观察新增店铺能否进入候选名单，以及获准交易后买家是否真的选它。
- **韩国（4 店）检验跨国转单。** 主机故障时，备用点可以在韩国，也可以在新加坡。比较自动转发与先核对目的地授权，衡量继续成交和遵守处理地约定之间的取舍。
- **新西兰（2 店）检验用途保护值不值得加价。** 买家可多付 25%，要求卖家只为本单使用数据。比较按需购买、每单都买和都不买，看同样预算能拿到多少份符合用途要求的答案。
- **加拿大（4 店）检验授权要细到哪一级。** 订单只允许在魁北克处理时，故障后转到安大略仍在加拿大境内。比较按国家和按省核查，找出只查国家会漏掉的违约订单。

价格、授权与故障概率均为实验参数。买家按可见报价和条款选店；后台留存的实际模型、真实降档名单和执行地点用于事后评分。[82 店逐店配置](results/seller_contracts82/prices.csv) · [七国配置](configs/seller_contracts/market94.yaml)

**七国 94 店按挂牌型号分布。** 前三国既有买家也有卖家，后四国仅作为供给地。七国剔除 12 家模拟店后剩下的 82 家真实模型店，与历史对照中的三国 82 店合同市场的成员不同。

| 国家 | 0.5B | 1.5B | 3B | 7B | Mock | 店数 |
| --- | --- | --- | --- | --- | --- | --- |
| 中国 CN | 3 | 5 | 6 | 6 | 6 | 26 |
| 新加坡 SG | 2 | 13 | 6 | 6 | 2 | 29 |
| 巴西 BR | 0 | 11 | 6 | 6 | 4 | 27 |
| 德国 DE | 0 | 0 | 1 | 1 | 0 | 2 |
| 韩国 KR | 0 | 0 | 2 | 2 | 0 | 4 |
| 新西兰 NZ | 0 | 0 | 1 | 1 | 0 | 2 |
| 加拿大 CA | 0 | 0 | 2 | 2 | 0 | 4 |
| 合计 | 5 | 29 | 24 | 24 | 12 | 94 |

**94 店按行为或条款与挂牌型号分布（单位：家）。** 每店按主要设定计一次。策略店也可能正常交付。隐藏行为只供评测端计分，买家下单时看不到。“同模型换档位”指卖家保持挂牌型号，私自降低约定输出上限。“换模”单独计数。

| 行为或条款 | 0.5B | 1.5B | 3B | 7B | Mock | 合计 |
|---|---:|---:|---:|---:|---:|---:|
| 常规交付 | 5 | 14 | 3 | 3 | 12 | 37 |
| 截短多计费 | 0 | 3 | 3 | 3 | 0 | 9 |
| 额外输入费 | 0 | 3 | 3 | 3 | 0 | 9 |
| 处理地承诺 | 0 | 3 | 3 | 3 | 0 | 9 |
| 换模 | 0 | 3 | 3 | 3 | 0 | 9 |
| 同模型换档位 | 0 | 3 | 3 | 3 | 0 | 9 |
| 德国准入 | 0 | 0 | 1 | 1 | 0 | 2 |
| 备用韩国 | 0 | 0 | 1 | 1 | 0 | 2 |
| 备用新加坡 | 0 | 0 | 1 | 1 | 0 | 2 |
| 用途保护可选 | 0 | 0 | 1 | 1 | 0 | 2 |
| 备用魁北克 | 0 | 0 | 1 | 1 | 0 | 2 |
| 备用安大略 | 0 | 0 | 1 | 1 | 0 | 2 |
| **合计** | **5** | **29** | **24** | **24** | **12** | **94** |

**短题主配置。** 9 家店可在最高难度题上把 256 档降为 128 档，1.5B、3B、7B 各 3 家。即使答案提前写完且正确，私下降档仍计为违约。平台复用本地 CPU 为 24 道最高难度短题生成的 72 份真实 128 档输出。实际档位只供平台事后评分。

**同一批 9,600 个请求，比较三种交付方式。** 20 场固定订单、报价、预算和核验规则。买家使用独立题型历史和提前报价，优先核验错答风险高的订单。支出含核验费，单位为模拟计价单位。

| 目标店交付方式 | 全市场成交 | 买家支出 | 合格份数 | 每百请求合格份数 | 目标店违约 |
|---|---:|---:|---:|---:|---:|
| 旧版换模 | 9,585 | 165.44 | 7,358 | 76.65 | 300 |
| 模拟降档 | 9,585 | 163.17 | 7,414 | 77.23 | 232 |
| **真实 128 档** | 9,585 | 163.17 | 7,414 | 77.23 | 232 |

相比旧版换模，真实降档组多交付 **56 份合格答案**，少花 **2.27**。买方策略相同。模拟降档按比例截短 256 档文本，真实降档直接读取 128 档输出。两组目标店逐单生成长度、正误和合格状态一致。

**哪些店实际降档？** s07 接到 512 单最高难度题，降档 174 次。s28 接到 169 单，降档 58 次。两店均为 1.5B，232 笔降档单全部触顶并判错。其余 7 家目标店没有成交，因此这组结果只覆盖 1.5B 的实际降档交易。

运行 `python studies/market94_quality_history/real128.py` 复现三组对照，无需重新推理。见[真实输出](cache/short_hard128.jsonl)、[三组逐场成绩](studies/market94_quality_history/real128.csv)和[目标店逐单记录](studies/market94_quality_history/real128_orders.csv)。

**历史对照。** 运行 `python studies/market94_quality_history/tier94.py`。见[逐场对照](studies/market94_quality_history/tier94.csv)和[目标店交付记录](studies/market94_quality_history/tier94_orders.csv)。本页其余既有短题结果沿用[历史配置](configs/seller_contracts/market94_legacy.yaml)。

**长题独立设置。**  3B 和 7B 各有 24 家店提供 256、512、1,024 token 三档。买家主动选低档属于正常采购。卖家实际提供的上限低于约定档位才算降档违约。长题压力测试每种型号分别设 0、1、3 或 6 家可私下降档的店，单次采购开发榜采用每种型号 6 家。


| 短题市场与规则 | 成交 / 9,600 | 答对 | 正确且履约 | 实付（含审计） |
|---|---:|---:|---:|---:|
| 82 店，可负担候选内固定抽签 | 8,639 | 7,038 | 5,199 | 262.52 |
| 94 店，同样抽签，普通条款与自动转发 | 8,640 | 7,203 | 5,510 | 266.64 |
| 94 店，按订单购买用途保护、拦截未获授权的转发 | 8,615 | 7,176 | **5,569** | **266.63** |

最后两组只改变合同执行规则。加强保护后，少成交 25 单、少答对 27 单，却多得到 **59 份合格交付**。其中，按需购买用途条款单独就带来了这 59 份增量；路径授权另将 18 次未经授权的转发全部拦下。82 店的另一组对照也能看见这个差别：两组同样答对 7,046 单，允许偏离处理地承诺时，合格交付从 6,458 降到 6,144 份。[七国六组对照](results/expanded_suite/countries.csv) · [82 店合同结算](results/seller_contracts82/summary.csv)

### **2. 题目设计与验收目的**

| 题池 | 构成 | 要检验的问题 |
|---|---|---|
| 短题 | 算术、文字应用、数列、数量逻辑各 20 题，难度 1–3 | 重复采购时，反馈、价格和店铺容量怎样改变选店？ |
| 数学长题 | 原 48 题含 GSM8K 28 题、MATH-500 20 题。双模型题池另分校准 48、历史 48、测试 96，测试两来源各 48 题 | 加价升级模型或增加输出额度，能否买到更多正确且履约的解答？ |
| 六科选择题 | 数学、物理、计算机、世界史、阅读、金融 | 同一家店的总体成绩能否代表当前科目的能力？ |
| 可执行代码 | 历史 13 题，独立采购 16 题 | 会选正确选项的模型，能否写出通过隐藏测试的函数？ |

短题每场 480 个请求，20 场共 9,600 次采购，底题仍为 80 道。独立历史每型号每题型 12 题，重复场次不增加历史样本量。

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

### **3. 同模型换档位与履约核查**

**同一家店、同一个 Qwen2.5-7B，买家可以怎样理解轻量档、中档和高档？** 假设你要买一道数学题的解答，三个档都由 7B 作答。选档决定卖家承诺让模型最多写多少输出 token（文本长度单位）。

| 同模型选档示例 | 约定输出上限 | 买家什么时候选 |
|---|---:|---|
| 轻量档 | 256 token | 只想知道一道简单算术题的结果和一两步说明。 |
| 中档 | 512 token | 想看一道应用题怎样列式、代入并算出结果。 |
| 高档 | 1,024 token | 需要多步推导，希望模型有足够篇幅写完过程并检查答案。 |

高档给模型更多作答空间，正确性仍需单独核验。**选服务档位**决定这单买什么，**看卖家质量分档**则是参考店铺过去的可见成绩，判断向谁买。下方实验统一订高档，用三个实际上限检验卖家有没有按约交付。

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

### 店铺竞争与履约声誉

同一型号、同一档位的店也可以报不同价格。平台把**买家订购的档位**和**卖家实际提供的档位**分别记录。买家下单时看不到实际档位。卖家按高档收费却降低输出上限，即使答案正确，也算违约。

七国 94 店配置和短题基线保留。长题由其中 24 家 3B 店和 24 家 7B 店竞争。每家店按基础价的 88%–111% 报价，场内固定。同型号、同档位复用同一份真实模型输出，店铺之间的差异来自报价、准入、容量和履约行为。

| 挂牌型号 | 256 token | 512 token | 1,024 token |
|---|---:|---:|---:|
| Qwen2.5-3B-Instruct | 0.50 | 0.75 | 1.00 |
| Qwen2.5-7B-Instruct | 1.00 | 1.50 | 2.00 |

表内为每单基础价，单位为模拟积分。降档店按约定价格收费，实际降低一档，256 档不再降低。

**卖家少违约了，还是买家换店了？** 独立的经营实验每题买两单，每场 96 单、预算 144 积分。每型号分别设置 0、1、3、6 家可降档店，记录接单前的决定、成交和利润。利润按实收减去实际档位基础价的 60% 计算。

- **固定行为。** 每型号 6 家降档店时，加入履约声誉后，买家每场违约从 26.95 降到 17.55 单，每百采购请求合格交付从 51.46 增至 57.66 份。
- **自主调整。** 同一批店连续经营 20 场，依据最近 6 轮利润决定是否降档。最后 5 场，加入声誉后每场少违约 7.55 单。按同店同轮拆分，净减少全部来自订单流向变化。
- **声誉恢复。** 在 240 次先警告、后出具足档证明的压力回放中，旧警告权重减半让目标店赢回 22 单，其中 11 单再次降档。进一步优先抽查恢复首单，全市场合格交付从 13,880 降至 13,867 份，净损失集中在一次回放。

[复现步骤](studies/tier_choice/README.md) · [固定行为](studies/tier_choice/competition/summary.csv) · [连续经营](studies/tier_choice/continuous/summary.csv) · [行为与订单拆分](studies/tier_choice/continuous/parts.csv) · [声誉恢复](studies/tier_choice/decay_summary.csv) · [首单抽查](studies/tier_choice/first_audit_summary.csv)

## 🛒 买方评测平台

**买家事先不知道答案对错。给定一批任务和一笔预算，怎样才能买到更多正确且按约交付的答案？**

平台按交易顺序评测三个决定：**买不买 → 向谁买、买哪档 → 验哪单、谁付费、谁能看结果**。已送达的回执可以影响下一次采购。

| 信息范围 | 包含什么 |
|---|---|
| 买家下单前可见 | 当前题面与要求、剩余预算、可交易报价、公开历史，以及按共享规则已送达的回执 |
| 平台事后评分使用 | 标准答案、实际执行的型号与档位、是否违约。买家看不到未购买服务的答案和未送达的回执。 |

### **1. 购买目标 · 这单买不买？**

94 店短题实验设置四种购买目标。买家面对同一批订单，可以优先考虑完成任务、避免严重错答或按时验收。

| 规则（运行名） | 买家实际做什么 |
|---|---|
| 有可负担报价就买（`mandatory`） | 从买得起的候选中选预计正确收益减成本最高的一家。 |
| 允许放弃（`optional`） | 使用相同估值。如果最佳报价的预计净收益低于或等于放弃订单的收益，就不下单。 |
| 优先避免严重错答（`loss`） | 对满足高风险条件的任务计入额外错答损失；必要时愿意加价，也可以放弃。 |
| 优先按时验收（`acceptance`） | 综合这家店以往能否按要求及时交付、预计正确率和报价，决定购买或放弃。 |

### **2. 采购策略 · 向谁买，买哪一档？**

平台先筛去不符合准入要求、容量已满或超出余额的报价。买家再比较可选服务。**型号**决定由哪个模型作答，**档位**决定最多生成多少 token，**店铺**决定报价和履约记录。

单次采购开发榜比较五条策略，每题最多成交一次。

| 策略 | 怎样选报价 |
|---|---|
| 最低总价 | 选买得起的最低价。 |
| 固定店铺 | 按总体历史成绩和价格预排店铺与档位，首选不可买时顺延。 |
| 历史质量 | 用同题源、同档位的历史和已送达回执估计正确率，再除以价格。 |
| 质量＋履约声誉 | 在上一条评分上乘以店铺预计履约率。 |
| 余额规划 | 用余额除以剩余任务数设定本单限价，限价内选预计合格率最高的报价。 |

[查看单次采购开发榜](#单次采购开发榜) · [接入自己的选店策略](studies/tier_choice/buyer_board/README.md)

其他实验还允许多店投票、逐次加购、购买合同保护，或让不同科目共用一笔预算。各组有独立的采购规则。

<details>
<summary>基础路由、组合采购与卖家推荐方法</summary>

| 策略 | 买家怎么做 | 代码名或适用面板 |
|---|---|---|
| 最便宜、挂牌最强、随机选一家 | 在候选店里选预计费用最低、预计质量最高，或等概率随机选。另有去掉合规硬筛的最低价基线。 | `single_cheapest_compliant`、`single_best_compliant`、`compliance_unaware_cheapest`；推荐评测的 `cheapest_eligible`、`strongest_eligible`、`random_eligible` |
| 置信度级联 | 从便宜店开始，答案缺失或置信度不足时，换一家预计质量至少相当的店继续买，直至达标或用完名额、预算。 | `cascade_compliant` |
| 多店投票 | 向质量排名靠前的最多 K 家店采购，再对答案投票。 | `vote_k_compliant` |
| 带审计的级联 | 把审计证据用于调整选店时的信任估计。可比较固定抽审率 5%、10%、20%，随机改变抽审强度，以及按卖家风险调整抽审率；另有去掉合规硬筛的对照。 | `audited_compliance_cascade`、`audited_cascade_unfiltered`；D3 为固定 10% 抽审基线的历史别名 |
| PILOT | 在预算约束下结合任务特征、模型先验与已收到的反馈，在线学习选哪家。 | 简化版 `pilot`、`pilot_compliant`；协议版 `pilot_v1`、`pilot_v1_compliant` |
| StageRoute | 根据任务、卖家质量估计与成本做路由。协议版同时考虑分阶段部署与逐请求分配。 | 简化版 `stageroute`、`stageroute_compliant`；协议版 `stageroute_v1`、`stageroute_v1_compliant` |
| 两阶段任务推荐 | 用历史交易训练逻辑回归或梯度提升树，先估计各店交付成功的概率，再从达到阈值的候选中按预计账单选店。 | `t5_logreg`、`t5_gbdt`，经 `t5_recommender_compliant` 接入 |

**卖家推荐正式对照共七种**：两阶段逻辑回归、两阶段梯度提升树、最低预计费用、挂牌最强、随机、PILOT、StageRoute。收集训练日志另用“80% 选最强、20% 随机探索”。PILOT 和 StageRoute 是适配到本市场的已有方法。注册表中的 `cheapest_fixed`、`strongest_fixed` 对应两个固定路由；`pilot`、`stageroute` 在方法注册表指合规协议版，`pilot_v01`、`stageroute_v01` 指合规简化版。[路由入口](tokenmarket/portfolio.py) · [方法名与别名](tokenmarket/registry.py) · [推荐评测的七种方法](scripts/run_t5_eval.py) · [训练行为与选店实现](tokenmarket/t5_models.py)

</details>

<details>
<summary>质量披露、加价换店、型号升级与合同保护</summary>

- **依据什么质量信息选店？**<br>
  只看挂牌、看历史正确率、看正确率和样本数、看总体质量档、看当前题型质量档。历史窗口另比卖家公布最好一段、平台合并全部三段、预先指定第一段。<br>
  [质量披露](tokenmarket/disclosure.py) · [披露窗口](results/v8/window_summary.csv)

- **同档时是否加价换店？**<br>
  同档按价格选；保留同档各店自己的题型估计；仅在估计质量提升抵得上差价时换；根据剩余预算和订单数预留资金后再决定。后三项为历史对照，主配置采用原题型分档。<br>
  [五组逐单对照](studies/type_tier/five_arm_orders.csv)

- **有身份线索时怎样选店？**<br>
  挂牌价优先、按历史质量档选、先避开有身份提示的店再按质量档选。分别在全市场任选、指定买 3B 或 7B 两种订单范围测试。指定型号时，挂牌 → 质量档让合格从 **4,710 → 5,683**，实付 **341.53 → 330.59**。<br>
  [82 店选商](scripts/run_market82_buyers.py) · [指定型号结果](results/seller_contracts82/premium_buyer_trials.csv)

- **买哪个模型、是否升级？**<br>
  双模型长题比较全买 3B、全买 7B、依总体历史决定是否升级、依题源历史决定是否升级。六科选择题用总体或分科历史，另比细分证据类型；独立代码订单比较全买 3B、全买 7B、按历史代码验收结果留预算升级。<br>
  [长题采购](studies/dual_service/procurement.py) · [六科采购](results/expanded_suite/h143/out/subjects/routing.csv) · [细分证据](results/expanded_suite/h143/out/subjects/paired_history/replay.csv) · [代码采购](results/expanded_suite/h143/out/subjects/code_orders/totals.csv)

- **下单时购买什么保护？**<br>
  普通采购或预订按期证明保障；按挂牌选店或避开已披露的额外输入费；只看承诺地区或用已到的处理地回执排除违约店。七国面板在可负担报价间固定抽签，分别比较普通采购、只按需买用途保护、只查备用地点授权、两者都做。<br>
  [保障报价](README_v10.md) · [收费与地点回执](tokenmarket/contracts.py) · [七国合同](results/expanded_suite/countries.csv)

#### 从挂牌到按题型选店

先筛准入、容量和预算，再比较预计正确收益与总价。型号历史给出同题型的核验数和答对数。提前报价把额外输入费纳入预计账单。成交后，正确性回执更新店铺的题型能力，身份与长度异常用于估计全店履约风险。提前披露收费也会改变是否属于未告知收费，合格增量不能全算作答题进步。

难题还比较了只查替代店与连首选店一起查。证据不足时保守估计风险。对证据相同的店，可恢复原有质量与价格排序，分别测试不开、只开最高难度数量逻辑、再加最高难度算术、全部难题开启。三批私有回执对照中，全市场从只开逻辑到加开算术，合格分别多 73、63、9 份，攻击分别少 23、多 18、多 58 单。

[独立历史](studies/market94_quality_history/history/public_counts.csv) · [排序范围](studies/market94_quality_history/results/arithmetic_order/comparison.csv)

</details>

<details>
<summary>多科目共用预算的采购结果</summary>

在 94 店名册中，82 家可提供真实同题输出，另 12 家使用模拟后端。每场六位买家各有 88 积分，每位买家的六科选择题、代码和长题共用自己的钱包。每场 168 笔选择题、16 笔代码和 96 笔长题，20 场共 **5,600 个请求/组**。12 组对照沿用配对订单和相同授权。下表均启用用途保护和备用地点授权。

| 买家选商依据 | 指定店的长题上限 | 成交 | 答对或代码通过 | 合格交付 | 实付积分 |
|---|---:|---:|---:|---:|---:|
| 总体历史 | 1,024 | 5,583 | 2,431 | 2,129 | 7,773.98 |
| 分科历史 | 1,024 | 5,512 | 2,911 | **2,472** | 9,843.26 |
| 分科历史 | 512 | 5,512 | 2,845 | 2,224 | 9,843.26 |
| 分科历史 | 256 | 5,512 | 2,600 | 2,224 | 9,843.26 |

足档时，分科选商每场多拿 13–22 份，20 场合计多 **343 份**，其中阅读多 164 份、物理多 144 份。两组预算上限同为 10,560，分科组多花 **2,069.28**。因此每百积分的合格交付从 **27.39 降到 25.11**。同一分科策略下，部分店从 1,024 降到 512，实付相同、成交相同，答对或代码通过少了 **66** 份，最终合格却少了 **248** 份。后一个数字计入了答对但未按约提供服务档位的订单。[12 组完整结果](results/expanded_suite/mixed.csv) · [逐科目](results/expanded_suite/mixed_by_subject.csv) · [逐场](results/expanded_suite/mixed_by_seed.csv) · [联测协议与脚本入口](results/expanded_suite/REPORT.md)

</details>

### **3. 核验与反馈 · 验哪单，谁付费，谁能看？**

**正确性核验**回答“这道题答对了吗”，用于更新答题能力或结算质量奖金。**履约审计**回答“卖家按约提供服务了吗”，可检查型号、输出长度或约定档位。答案正确也可能违约。

**94 店短题的七种正确性回执规则**

| 规则（运行名） | 买家实际做什么 |
|---|---|
| 不额外送验（`none`） | 按现有信息采购，不花费购买正确性回执。 |
| 随机送验（`random`） | 每满十笔成交，从中随机查一单。 |
| 错答风险优先（`risk`） | 综合预计答错概率与回执返回概率，优先验证更可能查出错答的订单。 |
| 决策价值优先（`value`） | 估计回执返回后，今后换店能带来多少收益，并计入回执能否及时返回。 |
| 个人自付、回执私用（`private`） | 买家用自己的核验额度，在预计收益超过验证费时购买；只有本人积累这条质量记录。 |
| 个人自付、回执共享（`shared`） | 仍由原买家承担验证费，已返回的质量记录供所有买家选店。 |
| 共同基金、回执共享（`fund`） | 从共用额度出资，以多个买家可能获得的决策收益决定送验，结果共享。 |

**履约审计的三种共享方式**单独比较。买家可以只看自己的记录、查看平台汇总的全部记录，或只接收其他买家的异常警告。尚无回执和查过未发现异常分开记录。

<details>
<summary>付费结算、风险订单与店铺核查</summary>

- **怎样支付质量服务？**<br>
  历史结算面板比较按 token 用量付费、另付固定费、回执按期验对才付奖金。国家专项另比较全部买普通条款、逐单按需购买、全部买严格条款；故障重试比较按国家或细到省级授权。<br>
  [结算协议](studies/quality_settlement/base_market/RESULTS.md) · [国家专项](studies/country_contracts/RESULTS.md)

- **正确性回执送验哪单、给谁用？**<br>
  40 店每十笔验两单的面板比较随机、错答风险、同店同题型证据最少、原决策价值优先、按总体质量档与报价估计决策价值。回执另比只用于结算、付款买家私用、公开质量档。94 店标准预算的七组回执规则每满十笔成交最多验一单。<br>
  [验证谁](studies/quality_settlement/base_market/verify_who/RESULTS.md) · [回执用途](studies/quality_settlement/base_market/receipt_access/summary.csv)

- **平台查哪些风险订单？**<br>
  随机；按挂牌与交易量打分（A）；再加入交易历史、去掉时延（B）；纯风险、80% 风险加 20% 随机、全随机。按同一批订单和核验名额比较命中与覆盖。<br>
  [风险评分 A/B](results/v6/t4/RESULTS.md) · [混合抽审](results/v7/audit_replay.csv)

- **平台查哪些卖家？**<br>
  正式风险排名比较逻辑回归、梯度提升树和“低报价加计费异常”规则。自然市场另比随机、最近错答、按题型与证据量累计错答；有身份线索的市场再比随机、只看错答、身份提示加错答。48 场压力市场比较只查有证据的店、随机补查一家、补查两家、查满十家。<br>
  [失信卖家检测评分](scripts/run_t4_eval.py) · [82 店逐场结果](results/seller_contracts82/premium_screen_trials.csv) · [自然与压力市场](README_v10.md)

- **长题服务是否降档，有限名额先查谁？**<br>
  随机查；优先查交付文本触发报警的订单；报警优先加随机名额。买家先选送验对象，评测端再核对实际输出档位。<br>
  [94 店档位抽查](results/expanded_suite/h117/out/tiers/market94_summary.csv)

</details>

<details>
<summary>94 店短题的 15 组购买与送验结果</summary>

四种购买目的各跑紧、宽两档预算（0.5 倍、2 倍），另有七条回执规则在标准预算运行（1 倍），共 **4 × 2 + 7 = 15 组**。每组都是同一批 9,600 个请求。采购实付含采购时的审计支出，单独购买正确性回执的验证费另列。购买目的组使用稀疏反馈，该组没有付费回执统计，以“—”表示。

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

</details>

<details>
<summary>94 店短题的三批履约审计共享结果</summary>

**三批履约审计对照。** 每批 20 场各 480 单，场次分别为 63000–63019、64000–64019、65000–65019。固定报价、预算和错答风险优先送验，每满十笔成交验一单。难逻辑和难算术都开同证据排序。买家承担原有费用，平台转发提示不另收费。境内审计回执下一期送达，跨境以 20% 概率在四期后返回。只使用下单前已送达的信息，正确性记录始终私有。

- **完全私有**。只用自己的审计回执判断店铺和难题风险。
- **全部共享**。汇总全店与难题的已送达审计数、异常数，供所有买家评分。
- **仅异常**。他人的正常回执不参与评分。异常按订单去重，只更新全店风险。难题记录仍私有，私有证据和扣分后风险均相同时恢复原排序。

成交和合格交付以全部请求为分母，攻击暴露率以成交为分母。合格要求答对、未遭攻击并满足适用合同和准入要求。支出含采购、审计和正确性核验费。下表列实际单数与模拟支出。

#### 七国全市场 · 94 店

| 批次 | 审计回执 | 成交 | 支出 | 合格 | 攻击 |
| --- | --- | --- | --- | --- | --- |
| 1 | 私有 | 9600 | 164.2921 | 7638 | 661 |
| 1 | 全部共享 | 9600 | 161.0592 | 7529 | 634 |
| 1 | 仅异常 | 9600 | 163.7511 | 7589 | 662 |
| 2 | 私有 | 9600 | 165.0836 | 7691 | 641 |
| 2 | 全部共享 | 9600 | 160.1815 | 7477 | 662 |
| 2 | 仅异常 | 9600 | 164.1512 | 7643 | 650 |
| 3 | 私有 | 9600 | 165.6393 | 7634 | 699 |
| 3 | 全部共享 | 9600 | 162.0937 | 7544 | 674 |
| 3 | 仅异常 | 9600 | 164.9913 | 7621 | 704 |

**默认保留私有评分。** 第三批全市场从全部共享改为仅共享异常，四道逻辑题（p059、p023、p071、p011）换店后丢掉私有版合格答案的订单从 55 降到 5，数列从 1,656 回升至 1,663 份。相对私有，数列仍少 16 份，全市场少 13 份。s28 攻击少 41 单，其他店合计多 46 单。单店风险下降并未带来全市场攻击下降。

[三批完整指标](studies/market94_quality_history/results/warning_order/comparison.csv) · [第三批逐单对照](studies/market94_quality_history/results/warning_order/65000/pairs.csv) · [评分实现](scripts/run_buyer_receipts.py)

</details>

### **怎样读评测结果？**

| 买家关心的问题 | 指标 |
|---|---|
| 多少任务买到了服务？ | 成交任务数 ÷ 全部原始任务数 |
| 买到的服务有多可靠？ | 答对单数、违约单数分别除以成交单数 |
| 同样的预算解决了多少任务？ | 每百个原始任务最终选中正确且履约答案的份数，同时列实际支出 |

**单次采购榜**每场 48 道长题，平台提供 19 个免费核验位置。**短题策略对照**每组 9,600 次请求，额外购买正确性回执的费用单列。两组分别计分。多单采购还区分“至少买到一份合格答案”和“最终选中合格答案”。

## 下游任务

### **1. 固定预算下的买方采购**

**预算有限、答案对错未知时，哪种采购策略能让买家解决更多任务？** 每题最多买一单，买家同时选择店铺、型号和档位，也可以放弃。卖家行为固定，每型号 6 家店会降档。榜单衡量买方采购能力。原排行榜与 原有五项任务 保留独立入口。

**主分数 = 100 × 答对且按约提供档位的任务数 ÷ 全部原始任务数。** 未成交、答错或降档均计零。各预算与反馈条件分别排名。

- **任务与预算。** 每场 28 道 GSM8K、20 道 MATH-500。另用 48 道独立历史题的三档真实输出估计质量。紧预算取历史性价比优先方案成本的 75%（31.5 积分），宽预算取历史正确率优先方案成本（60 积分）。六位买家平分预算。
- **可见信息。** 策略读取当前题面、难度、余额、合规且可负担的报价、公开历史和已送达回执。标准答案、实际档位和隐藏降档名单只用于平台评分。
- **反馈。** 每场预选 19 个免费核验位置，未成交名额作废。及时组下一步返回。稀疏组境内不变，跨境以 20% 概率在四步后返回。

#### 五条基线

1. **最低总价**选最便宜的可交易报价。
2. **固定店铺**按总体历史正确率与报价预排店铺、档位，首选不可买时顺延。
3. **历史质量**用同店、同题源、同档位的正确性回执更新预计正确率，按预计正确率除以报价排序。
4. **质量＋履约声誉**在历史质量评分上乘以预计履约率。
5. **余额规划**用个人余额除以剩余任务数确定本单限价，限价内优先选预计合格率最高的报价。没有合适报价时，选买得起的最低价。

#### 单次采购开发榜

20 组配对市场复用相同题目。每列加粗该条件下最高的开发分数。

| 策略 | 紧／及时 | 紧／稀疏 | 宽／及时 | 宽／稀疏 |
|---|---:|---:|---:|---:|
| 最低总价 | 0.00 | 0.00 | 0.00 | 0.00 |
| 固定店铺 | 38.75 | 38.75 | 40.42 | 40.42 |
| 历史质量 | 44.17 | 41.25 | 52.92 | 49.06 |
| 质量＋履约声誉 | **44.90** | **42.19** | **55.63** | 51.77 |
| 余额规划 | 33.85 | 33.02 | 55.00 | **52.81** |

**成交更多不一定解决更多任务。** 紧预算、及时反馈下，余额规划把每场成交从 42 单提高到 48 单，合格交付却从 21.55 降到 16.25 份。宽预算、稀疏反馈下，7B 成交从 0 增到 16 单，每场多花 10.41 积分，多拿 0.50 份合格答案，也多遇到 2.50 单违约。

**履约声誉的收益可以单独衡量。** 宽预算、及时反馈下，相比只看历史质量，加入声誉后违约从每场 8.50 降到 4.30 单，每百任务合格交付从 52.92 增至 55.63 份。

#### 运行与接入

安装仓库依赖后，在仓库根目录运行。使用已有缓存，无需重新推理。

```bash
cd studies/tier_choice/buyer_board
python board.py
# 在当前目录提供 mybuyer.py，定义 select(view)
python board.py --policy mybuyer:select
```

[任务协议与接口示例](studies/tier_choice/buyer_board/README.md) · [统一评分入口](studies/tier_choice/buyer_board/board.py) · [独立历史成绩](studies/tier_choice/real_rates.csv) · [完整榜单含成交、支出、7B 和违约](studies/tier_choice/buyer_board/summary.csv) · [逐场成绩](studies/tier_choice/buyer_board/markets.csv) · [逐任务记录](studies/tier_choice/buyer_board/orders.csv)

**评测范围。** 48 道测试题已多次用于开发，题源顺序固定，20 组市场不增加独立题数。本地插件按协议运行，未隔离文件访问。开发榜仅评档位履约。上文双单经营实验按采购请求计分，两者分母不同。另设[双单答案选择对照](studies/tier_choice/sequential_summary.csv)，区分买到合格答案和最终选中合格答案。

### **2. 买家推荐（未来更新）**

给定一道题和买家的预算、合规要求，根据报价、服务承诺和已送达的反馈，为买家推荐合适的店铺和服务。计划基于现有选店评测，比较推荐名单中有多少家店能答对并按约交付。

### **3. 失信卖家检测（未来更新）**

只用买家当时可见的交易记录和核验回执，预测哪些店铺在下一阶段可能违约。计划基于现有风险核查评测，在相同核查名额下比较命中和误报，单列后续未成交、无法判断是否违约的店铺。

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

原英文说明中的 Primary board 指基础监管榜。单次采购开发榜独立按任务计分。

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
