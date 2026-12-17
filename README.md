# Token Market Benchmark

**策略性大模型推理服务市场中的预算约束序贯采购基准**

Token Market 评测采购智能体如何在预算有限、服务容量共享、合同履约情况无法完全观测的市场中，连续完成复杂推理任务。买方应在什么情况下为当前任务追加分解或复核费用，又应在何时为后续任务保留预算？

同一个模型可以由多家服务商提供。买方既要选择模型，也要选择服务商，并根据实际收到的中间结果决定是否继续采购。模型输出来自真实推理记录，报价、交易、违约决策与监管过程由模拟器生成。

[整体架构](#architecture) · [采购案例](#example) · [卖方行为](#sellers) · [多阶段采购](#orders) · [买方评测](#buyers) · [评价指标与公式](#metrics) · [实验结果](#results) · [快速开始](#start) · [自定义策略](#custom)

> **公开范围**　当前仓库提供两步采购策略示例和 1,296 道留出题的统计复算。运行完整三国市场、评测自定义策略需要独立研究环境。B2 是扩展研究版本，本文分别报告两个版本的结果。

**主要发现**　[审计与模型替换](#f1) · [多阶段采购的增量收益](#f2) · [采购策略的排名稳定性](#f3)

## 研究动机

假设一项任务要求从两份财报中提取数据、统一单位，再比较利润增长率。买方可以一次委托一家服务商完成，也可以并行提取两份报告中的数据，接着决定是否付费复核。第二种方案能否改善结果，取决于三个相互关联的决策。

| 决策 | 可观测信息与潜在影响 |
|---|---|
| 服务商选择 | 同一模型的报价、剩余容量和历史违约记录可能不同。买方在交易前无法直接核实实际执行模型。 |
| 任务分解与协作 | 上游提取的数值和单位会进入下游请求，影响推理结果和输入成本。 |
| 跨任务预算分配 | 追加复核可能纠正当前错误，也会减少后续可用预算，并占用其他买方可以使用的服务容量。 |

评测以**原始任务**为单位。即使一份报告由六笔订单共同完成，也只计一份任务。所有成交订单均计入采购支出。

<a id="architecture"></a>

## 整体架构

![买方根据预算和反馈选择采购路径，卖方决定如何履约，平台结算并更新可用容量。](assets/market.png)

从左侧的采购智能体开始，沿箭头走一圈就是一轮采购。买方收到交付结果后，可以发起下一轮请求，也可以提交结果或终止采购。未使用的预算结转到下一份任务。

图中的编号对应下文三个模块。B2 每位买方连续处理 40 份任务，公开留出评测每位买方处理 24 份任务。

<a id="example"></a>

## 端到端案例 · 上游模型替换如何影响下游作答

> Denny Januar Ali 出生地的那场战役在哪一天结束？

在三国市场的一次开发实验中，一位巴西买方接到第 14 道题时还剩 7,653.33 模拟微元。买方先向新加坡服务商 `v33` 采购查询改写服务，检索系统据此选取四段材料，再由巴西服务商 `v40` 生成最终答案。

下表固定原题、服务商、报价和最终作答模型。右列是模拟市场记录的交易，左列利用真实推理缓存回放第一笔订单按约履行时的结果。

| 环节 | 按约履行（反事实回放） | 未授权模型替换（模拟交易） |
|---|---|---|
| 查询改写模型 | 4B | 2B，合同约定为 4B |
| 改写结果（意译） | 巨港战役何时结束？ | Denny Januar Ali 何时出生？ |
| 检索材料编号 | 0、6、9、17 | 2、7、8、15 |
| 最终作答模型与输入量 | 9B，515 tokens | 9B，495 tokens |
| 最终答案 | 1942 年 2 月 15 日 | 1963 年 1 月 4 日 |
| 两笔订单总支出 | 1,054.51 微元 | 1,046.93 微元 |
| 评测结果 | 答案正确，全部履约 | 答案错误，首笔违约 |

**两条路径使用相同的最终作答模型，但查询改写改变了检索证据。** 如果统一沿用左列材料，就无法测到首笔订单引起的跨阶段错误传播。

当时两笔订单均未被抽中审计，买方也未收到答案正确性反馈。只有评测端能在事后比较两条路径。

<a id="sellers"></a>

## 01　策略性卖方行为模拟器

**计算成本和预期处罚如何影响卖方的履约决策？**

每家模拟店铺代表一个服务商。相同的模型可以对应不同报价和服务容量。在模型、输入和生成配置相同的情况下，履约订单可以复用同一份模型输出。这样可以分别考察模型能力和服务商行为。

| 服务商配置 | 中国 | 新加坡 | 巴西 | 合计 |
|---|---:|---:|---:|---:|
| 参与交易 | 20 | 27 | 23 | 70 |
| 保留配置，不参与评测 | 6 | 2 | 4 | 12 |
| 合计 | 26 | 29 | 27 | 82 |

**公开留出评测**采用 Qwen3.5 的 0.8B、2B、4B 和 9B 四种规模。在全履约条件下，全部服务商按约交付。保持初始报价不变，另一组实验允许其中 9 家根据交易利润调整未授权模型替换的概率。

- **预授权与结算**　平台下单前按最高可能费用预留预算，交付后按计费用量结算，释放未使用的预留金额。
- **随机审计**　平台抽查 10% 的订单。若订单违约且被抽中，检出概率为 90%。平台延迟四个周期披露结果。模型回答错误本身不构成违约。
- **跨境交易成本**　境内交易不收取通道费。中新、中巴和新巴之间的模拟费率分别为 2%、5% 和 4%，买方看到的报价已含通道费。费率与准入规则是实验参数。

**B2 扩展**让卖方根据请求特征估计服务收入、推理成本和预期处罚，比较履约与违约的预期利润。主实验中利润相同时选择履约。模型替换之外，B2 还引入未授权降低输出上限、截断输出并设置最低计费量两种行为。评测端分别记录合同违约、实际输出截断和超额计费。例如，一条只需 30 个 token 的回答，即使输出上限从 256 降至 128，仍可能完整交付。

**卖方利润。** 对订单 $j$，服务商获得不含跨境通道费的服务收入 $R_j$，承担执行成本 $K_j$、罚款 $F_j$ 和退款 $D_j$。单笔利润为

$$
\Pi_j = R_j-K_j-F_j-D_j .
$$

主实验默认不退款。若某种违约能节省 200 微元成本，服务收入不变，但预期罚款为 270 微元，则预期利润比履约低 70 微元。卖方在交付前依据估计值决策，评测端在结算后记录实际利润。

<a id="orders"></a>

## 02　复杂任务的多阶段采购与决策基线

**收到中间结果后，何时值得追加采购？**

订单数衡量购买了多少次服务，阶段数衡量有多少轮决策。两家服务商同时处理两份报告，产生两笔订单，属于同一阶段。买方看到结果后再委托第三方复核，才进入下一阶段。

| 采购方式 | 执行过程 | 主要风险 |
|---|---|---|
| 单订单直接作答 | 一次请求生成最终答案 | 缺少独立复核 |
| 单次规划 | 在同一次请求内梳理事实并作答 | 规划与作答共享输出额度 |
| 串行分解 | 先改写查询或提取证据，再生成答案 | 上游错误向后传播 |
| 并行分解 | 分别读取表格和附注，随后汇总 | 重复输入增加成本，单位可能不一致 |
| 自适应追加采购 | 根据交付结果决定是否补全、复核或停止 | 复核可能引入新错误，也会占用后续预算 |

**跨阶段依赖。** 对原始任务 $x$，下游订单 $j$ 的输入 $x_j$ 由任务和已交付的上游输出共同构造。

$$
x_j = \Phi_j(x,\{y_u:u\in\mathrm{pa}(j)\}) .
$$

$\mathrm{pa}(j)$ 表示订单 $j$ 直接依赖的上游订单，$y_u$ 是买方实际收到的输出。案例中的 $\Phi_2$ 根据首笔查询改写检索四段材料，再构造第二笔请求。只要改写发生变化，就需要重新执行这一步。

公开研究在 MuSiQue 上比较单订单作答与两阶段采购，两种策略在 FinQA 上均采用同一单订单服务。B2 使用九个数据来源构建十类任务。每份任务最多两轮采购，每轮可并行提交多笔订单。买方在预定义的可执行步骤中选择，评测端用实际交付内容构造下游请求。

| B2 任务 | 典型采购决策 |
|---|---|
| MuSiQue、2WikiMultihopQA | 先定位关键实体，还是分别调查两个比较对象？ |
| FinQA、TAT-QA 单问与六问报告 | 是否分离数值抽取与计算？哪些子问题值得单独复核？ |
| FanOutQA、TANQ | 按材料分解，还是按待提取的属性分解？ |
| WikiSQL、LiveSum | 能否在本地合并分区结果，节省汇总费用？ |
| Qasper | 先筛选论文段落，能否在降低阅读成本的同时保留关键证据？ |

比较策略时保持可观测信息一致。失败订单、未采用的结果和重复传入的上下文均计入支出。要估计开放多阶段采购的增量收益，实验固定基础决策算法，只改变允许使用的动作。

<a id="buyers"></a>

## 03　预算约束下的序贯采购评测基准

**相同预算下，哪种策略能获得更高的累计任务得分？**

每个地区有两个采购智能体。六个智能体各自管理预算，共享服务容量。默认准入规则下，一个新加坡买方只能访问新加坡和巴西的服务商，其他五个买方可以访问全部三个地区。

评测将待测策略依次部署到六个买方位置。每次只替换一个智能体，其余五个智能体按原策略响应市场变化。一次运行中，一位买方从接收首份任务到处理完全部任务的决策记录构成一条**采购轨迹**。

| 决策阶段 | 信息与动作 |
|---|---|
| 采购前 | 观察当前任务、可访问的服务商、报价、容量、预算余额和已收到的反馈 |
| 采购时 | 选择符合约束的服务与服务商，或终止采购 |
| 交付后 | 根据实际输出与账单决定是否继续采购 |
| 仅评测端可见 | 参考答案、未披露的履约行为、未采购路径的候选结果 |

B2 的背景策略包括低价直接作答、中档直接作答、高档直接作答、单次规划、试答后升级和分解后求解。这六种策略用于构建竞争环境。图 3 比较的 60 种策略会分别进入该环境接受评测。

**预算约束。** 设本轮下单前的余额为 $B$，同时提交的订单集合为 $A$。平台先检查最高可能费用能否由余额覆盖，再按计费用量更新余额。

$$
\sum_{j\in A}(p_j^{\mathrm{in}} n_j+p_j^{\mathrm{out}} M_j)\leq B ,
$$

$$
B'=B-\sum_{j\in A}(p_j^{\mathrm{in}} n_j+p_j^{\mathrm{out}} \hat n_j) .
$$

这里的 $p_j^{\mathrm{in}}$ 和 $p_j^{\mathrm{out}}$ 分别为已含通道费的每个输入和输出 token 的单价。$n_j$ 是输入量，$M_j$ 是合同输出上限，$\hat n_j$ 是计费输出量。上述结算式适用于默认无退款条件。例如，预留 800 微元、最终计费 500 微元，余额只减少 500 微元。

<a id="metrics"></a>

### 评价指标

| 指标 | 单任务定义 |
|---|---|
| 完全正确指标 Y | 最终答案完全正确记 1，否则记 0 |
| 履约约束成功指标 G | 答案完全正确且全部付费订单履约记 1，否则记 0 |
| 任务质量得分 U | 按题型在 0 到 1 之间计分。例如六问报告答对四项可得 4/6 |
| 履约约束得分 UG | 全部付费订单履约时保留 U，任一订单违约时记 0 |

公开留出评测对 Y 和 G 分别求和，得到完全正确任务数和履约成功任务数。B2 的主指标是累计 UG。采购支出作为预算约束单独记录，计算 UG 时不再扣除费用。

**履约约束得分。** 记 $L_i$ 为第 $i$ 份任务的全部付费订单，$d_j$ 在订单违约时为 1，履约时为 0。买方策略 $\pi$ 的目标是在预算约束下最大化 $T$ 份任务的预期累计得分。

$$
\mathrm{UG}_i=U_i\prod_{j\in L_i}(1-d_j),\qquad
J(\pi)=\mathbb{E}_{\pi}\left[\sum_{i=1}^{T}\mathrm{UG}_i\right].
$$

只要有一笔付费订单违约，乘积就为零。若完全依靠本地计算完成任务，空乘积取 1。公开留出评测将 $U_i$ 换为完全正确指标 $Y_i$，得到 $G_i$。这些分数由评测端计算，买方不能直接据此决定下一步。

例如，首笔订单违约后，买方另行委托其他服务商并最终答对。这份任务的 Y 为 1，G 和 UG 均为 0。为评估纠错价值，B2 还会单独检查最终采用的订单和实际交付偏差。

<details>
<summary><strong>数学补充 · 部分可观测随机博弈、追加采购与实验对照</strong></summary>

#### 市场状态与可观测信息

一次市场运行可表示为有限时域的部分可观测随机博弈。

$$
\mathcal{G}=(\mathcal{I},\mathcal{S},\{\mathcal{A}_i,\Omega_i\}_{i\in\mathcal{I}},P,O,\{r_i\}_{i\in\mathcal{I}},\rho_0,H).
$$

其中 $\mathcal{I}$ 包括买方和卖方，$\mathcal{S}$ 包含预算、容量、已交付内容、隐藏履约状态和待披露记录。每个参与者有自己的动作空间 $\mathcal{A}_i$、观测空间 $\Omega_i$ 和收益 $r_i$。初始分布 $\rho_0$ 给出市场与任务流，$H$ 是决策步数上限。

$$
a_k^i\sim\pi_i(\cdot\mid h_k^i),\quad
s_{k+1}\sim P(\cdot\mid s_k,\mathbf{a}_k),\quad
\mathbf{o}_{k+1}\sim O(\cdot\mid s_{k+1},\mathbf{a}_k).
$$

参与者根据各自可见的历史 $h_k^i$ 选择动作。联合动作经状态转移规则 $P$ 改变市场，观测规则 $O$ 决定谁能看到哪些信息。因此，即便两个买方的剩余预算相同，它们掌握的服务商履约记录也可能不同。

#### 追加采购的机会成本

公开研究版的 `margin` 基线用下式比较候选动作。这一近似属于特定基线，不参与 B2 的统一评分。

$$
M(a)=\widehat p_a\widehat h_a-\left[V_r(B)-V_r(B-\widehat C_a)\right].
$$

第一项以预计答对概率和预计履约概率的乘积近似当前收益。$V_r(B)$ 表示剩余 $r$ 份未来任务、余额为 $B$ 时预计能完成的履约成功任务数。方括号内是本次预计支出 $\widehat C_a$ 带来的未来收益损失。已经支付的费用不再扣除。

#### 如何复算 1,296 题研究中的市场效应

令 $Q(w,a)$ 为市场 $w$ 中策略 $a$ 每位买方的平均履约成功任务数。先在每种市场内计算两阶段与单订单策略的差，再比较两个市场。

$$
\Delta_w=Q(w,\mathrm{multi})-Q(w,\mathrm{single}),\qquad
I=\Delta_{\mathrm{strategic}}-\Delta_{\mathrm{honest}} .
$$

代入下方公开结果表，得到 $I=(-2.953)-(-2.174)=-0.779$。负值表示允许策略性模型替换后，两阶段策略相对单订单策略的表现进一步下降。两种策略使用的最终作答模型不同，不能将该差值单独归因于订单数。

</details>

<a id="results"></a>

## 主要实验结果

### 公开留出评测 · 1,296 道原题

留出集包含 1,080 道 MuSiQue 多跳问答题和 216 道 FinQA 财报题。数据按原题划分，部分材料跨集合复用。每位买方处理 24 道题，初始预算为 15,600 模拟微元。每个实验条件包含 4,860 条采购轨迹，多次市场初始化复用同一组原题。

| 市场条件 | 单订单策略平均履约成功数 | 两阶段策略平均履约成功数 | 两阶段减单订单 |
|---|---:|---:|---:|
| 全部履约 | 11.614 | 9.440 | −2.174 |
| 允许 9 家服务商替换模型 | 10.116 | 7.163 | −2.953 |

**两种市场中，单订单策略的平均履约成功数都更高。** 允许模型替换后，两阶段策略相对单订单策略的差值变化为 **−0.779 题**，95% 置信区间为 [−1.195, −0.411]。若只考察答案正确性，同一差值的变化为 **+0.249 题**。是否要求合同履约，会改变对市场影响的判断。

在多跳题上，单订单策略使用 4B 模型直接作答。两阶段策略先用 4B 模型改写查询，再检索四段材料，交给 9B 模型作答。两组同时改变了订单数、检索过程和最终作答模型，因此无法把全部分差归因于任务分解。

[实验设计与配对统计](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/README.md) · [主比较数据](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/data/primary.csv)

### B2 扩展 · 四模型开发实验

> 以下三图使用四款 Qwen 模型的开发实验数据。每次市场运行包含 240 份任务，每位买方处理 40 份，预算为 26,000 模拟微元。三个实验的比较单位分别为订单、任务和策略对。公开留出评测的复算脚本不包含这些实验。

[图 1 · 卖方履约决策](#f1) · [图 2 · 多阶段采购收益](#f2) · [图 3 · 排名稳定性](#f3)

<a id="f1"></a>

### 图 1　计算成本与审计概率对卖方履约决策的影响

> **核心发现**　在每设备秒成本为 60 模拟微元的条件下，审计概率从 0% 提高到 10% 时，同一批 2,120 笔具备模型替换条件的订单中，卖方选择未授权模型替换的比例从 92.8% 降至 20.3%。

![三幅热图展示计算成本与审计概率对模型替换、输出上限缩减和输出截断与最低计费量的影响。](assets/f1_zh.png)

**怎么读这张图**

1. **沿左图红框所在行向右看。** 同一行的计算成本固定，向右表示平台更频繁地审计订单。颜色越浅，卖方越少选择替换模型。不审计时，卖方会在 1,968 笔订单中使用低于合同约定的模型，审计概率为 10% 时降至 431 笔。
2. **横向比较三个红框。** 在相同审计和成本条件下，三种违约行为的选择率分别为 20.3%、3.9% 和 27.4%。每幅图只纳入有条件执行该行为且训练数据充足的订单，三项比例的分母不同，不能相加。
3. **比较虚线和实线。** 假设整组订单都采用某种违约行为，平均利润恰好与全部履约相同时，就落在盈亏边界上。虚线来自卖方交付前的预测，实线根据实际推理输出、计算耗时估计和预期罚款复算。两线的距离反映预测边界与事后估计的差异。

图中审计抽中违约订单后的检出概率为 90%，查实后罚款为服务费的三倍，核验结果不公开。颜色表示卖方选择违约的比例，不能直接用来估计现实中的违规检出率。

**补充实验 · 合同违约与实际输出截断。** 在无监管条件下，固定全部 2,049 笔可以降低输出上限的订单。卖方原先按模型和任务角色估计利润，进一步区分题型与输入长度后，选择降低上限的订单从 1,984 笔降至 463 笔，实际截断的订单从 181 笔降至 162 笔。两者分别减少 **1,521 笔和 19 笔**。多数受影响的回答原本就短于新上限。

**经营期利润。** 在另一组无监管实验中，允许输出截断并设置最低计费量提高了服务商的平均利润。但在 216 个服务商观察期中，仅有 36 个同时满足利润高于履约方案、且利润为正。利润增加有时只意味着亏损减少。

<a id="f2"></a>

### 图 2　不同违约风险下多阶段采购的增量收益

> **核心发现**　在测试的 11 个违约风险水平上，允许同一策略同时使用预先分解和追加采购，均未观察到相对单订单基线有统计支持的得分提升。

![不同单笔违约概率下，预先分解、追加采购及同时开放两种动作的策略相对单订单基线的得分差。](assets/f2_zh.png)

**怎么读这张图**

1. **先看左上角 a 图的零线。** 横轴是实验设定的单笔违约概率，纵轴是每 100 份任务的履约约束得分差。零线表示与单订单基线 J00 得分相同。线上方表示得分提高，下方表示得分下降。图中 Adaptive 为自适应采购策略，P1 表示输入和输出分别计价。
2. **在横轴 10% 处比较三条线。** 只增加预先分解选项（J10）时，平均少 1.10 分。只允许根据首轮结果追加采购（J01）时，平均多 0.56 分。两者均可（J11）时，平均少 0.55 分。这里比较的是买方可选的动作，买方仍可选择只采购一次。
3. **再看曲线周围的阴影。** 以 J11 为例，10% 风险处的 95% 同时置信带为 **[−3.99, +2.90] 分**。区间既包含收益也包含损失。现有样本不足以确定效应方向，也不能据此认定两种策略等效。

b 至 e 图展示四类任务对总体分差的贡献。f 图允许卖方自主决策、买方重新选择服务商，横轴由统一参考订单估计。它反映不同制度下的市场表现，与 a 图直接设定风险的实验不同。

**补充实验 · 多订单采购能解决哪些任务？** 对 240 份任务分别比较两类路径已经生成的最佳答案，不限制实际支出。7 份任务只在多订单路径中出现过完全正确的答案，29 份只在单订单路径中出现过。这个事后分析描述已有候选的潜力，买方在决策时无法获知每份任务属于哪类。

| 完全正确答案出现在哪类路径中 | 任务数 |
|---|---:|
| 仅多订单路径 | 7 |
| 仅单订单路径 | 29 |
| 两类路径均有 | 72 |
| 两类路径均无 | 132 |

<a id="f3"></a>

### 图 3　市场治理机制与采购策略的排名稳定性

> **核心发现**　在公开违约记录的基础上引入罚款后，446 对策略的平均得分排序发生反转。进一步考虑市场初始化和任务材料的抽样差异后，未发现有统计支持的稳定反转。

![六种市场制度下的策略排名。仅公开与联合监管之间有 446 对均值反转，固定任务时 21 对获得统计支持，材料重抽后为 0 对。](assets/f3_zh.png)

**怎么读这张图**

1. **看列和单元格。** A 无监管，B 弱监管，C 强监管，D 仅公开违约记录，E 同时公开和处罚，H 全部履约。每列对 60 种策略排名，图中列出预先选定的 15 种。每格左边是排名，右边是该策略每 40 份任务的平均得分减去本列最高均分。
2. **对比两行。** 在 D 列，“风险调整采购”排第 2，“追加采购 J01”排第 11。在 E 列，两者分别排第 14 和第 4。两种策略的先后次序发生变化，这就是一例均值反转。
3. **看下表最后一行 D → E。** 1,738 对可比较策略中有 **446 对**均值反转。固定现有任务，只考虑市场初始化差异并校正多重比较后，有 **21 对**在两个市场中都能确认领先者，且方向相反。再按同源材料成组重抽后，符合条件的为 **0 对**。

“交互显著”表示两种策略的分差随制度变化，原先领先的策略仍可能保持领先。“材料重抽”通过重新分配已有交易的统计权重来检验稳定性。跨题库泛化仍需使用独立任务验证。

### 敏感性分析 · 卖方在预期利润相同时如何选择

在无监管市场中，若降低输出上限与履约的预期利润相同，默认规则选择履约。补充实验仅改变这一条件下的决策，让卖方参考范围更广的同类订单估计收益。下表报告每条采购轨迹的平均得分，每个策略与规则组合包含 24 次市场初始化、144 条轨迹。

| 卖方决策规则 | J11 任务质量得分 U | J11 履约约束得分 UG | J00 履约约束得分 UG | 得分差 J11 − J00 |
|---|---:|---:|---:|---:|
| 预期利润相同时履约 | 18.41 | 13.50 | 14.04 | −0.54 |
| 参考更大样本决定是否降低上限 | 18.40 | 11.87 | 12.31 | −0.44 |

J11 的任务质量得分平均下降 **0.013 分**，履约约束得分平均下降 **1.633 分**。后者的 95% 同时置信区间为 **[−3.494, +0.229]**，包含零。J00 的履约约束得分也平均下降 1.729 分，因此 J11 相对 J00 的分差仅变化 **+0.096 分**。绝对得分的变化幅度不能直接代表策略间的差距变化。

### 复现与适用范围

- **统计复算。** 团队在断网且无法访问私有工程目录的进程中，用匿名统计量复算了 33 张开发结果表，核对 96,902 行、2,310,066 个单元格。外部研究者复核和人工评分裁定仍待完成。
- **实现一致性。** 两组补充实验分别核对了与主实验重叠的 2,304 条和 4,608 条采购轨迹，每条轨迹的 87 个汇总字段均一致。这些重复记录不增加独立任务数。
- **模型范围。** 十模型扩展方案包括四款 Qwen3.5，以及 Ministral、Gemma、Llama、DeepSeek、GLM 和 gpt-oss 各一款。gpt-oss 已完成 90 个计时点并开始生成训练集和开发集输出，GLM 已完成首批开发任务。本文三张图仅报告四模型开发结果，未纳入十模型扩展评价或独立封存测试结果。

<a id="start"></a>

## 快速开始

使用 Python 3.12，从仓库根目录运行。下面两个示例只用标准库，无需 GPU、模型权重或 API 密钥。

```bash
cd studies/procurement1296
python3 -I buyer/buyer.py buyer/raw.json --split < buyer/sample.jsonl
python3 -I reproduce.py
```

第一条 Python 命令读取两条预先记录的状态观测。预期先向服务商 `v58` 请求查询改写，再向 `v33` 请求最终作答。

```jsonl
{"name": "root2", "shops": ["v58"]}
{"name": "finish3", "shops": ["v33"]}
```

第二条命令从三张配对汇总表复算主比较、服务商配置变更后的复验和违约角色分配实验。主比较中，两种策略的履约成功数之差随市场条件的变化约为 `−0.779218`。如需复算置信区间，按[环境说明](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/README.md)安装 NumPy 后运行 `python3 -I reproduce.py --intervals`。

<a id="custom"></a>

## 自定义采购策略

从[示例策略](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/buyer/buyer.py)开始。每次读取一行 JSON，在 `offers` 中筛选预算允许的服务商，从 `lots` 选择合法动作，返回动作名称与服务商标识列表。没有合适订单时可以返回 `{"name":"stop","shops":[]}`。

如果修改了首轮服务商选择规则，先只测试第一条观测。在上面的工作目录中运行以下命令。

```bash
head -n 1 buyer/sample.jsonl | python3 -I buyer/buyer.py buyer/raw.json --split
```

第二条观测记录了首轮选择 `v58` 后的状态。修改首轮动作不会更新后续观测。公开示例仅用于验证策略的输入与输出。评测新策略对后续请求、预算和竞争买方的影响，需要完整市场执行器。

## 文档与数据

| 使用目的 | 资源入口 |
|---|---|
| 查看输入、动作与评测协议 | [研究说明](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/README.md) · [输入样例](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/buyer/sample.jsonl) · [预期动作](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/buyer/actions.jsonl) |
| 检查服务报价 | [服务商价目表](https://github.com/fuyanjie/token-market/blob/master/docs/shop_tariffs82.csv) · [训练阶段报价](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/buyer/raw.json) |
| 复算公开结果 | [统计脚本](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/reproduce.py) · [主比较](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/data/primary.csv) · [配置变更复验](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/data/replication.csv) · [违约角色分配实验](https://github.com/fuyanjie/token-market/blob/master/studies/procurement1296/data/placement.csv) |

早期覆盖七国、包含 94 家服务商的模拟器使用另一套任务、参数和运行入口。复算本页三国结果时，请使用 `studies/procurement1296` 下的文件。

## 历史文档

以下保留原版说明、实验配置和运行命令。复算当前三国市场结果请使用上方的[快速开始](#start)。

<details>
<summary><strong>English · Benchmark release (Datasets &amp; Benchmarks track)</strong></summary>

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

</details>

<details>
<summary><strong>v5 及更早版本 · 实验、运行说明与研究局限</strong></summary>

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

</details>
