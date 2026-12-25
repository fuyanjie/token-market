# 训练、开发与提交自己的买方

[首页](../README.md) · [卖方与市场](market.md) · [评分端](../judge/README.md)

## 从第一个买方开始

先在解压根目录运行 `python3 -B -S build_run.py ../tm-run`。下列命令在生成的 tm-run 目录执行。首次演练默认在可信的独立本地进程中运行。**仅执行自己审阅过的买方代码。** 普通子进程仍可访问宿主文件和环境变量。

| 文件 | 研究者怎么使用 |
|---|---|
| starter/buyer.py、starter/model.json | 简化的可编辑买方与训练得到的摘要 |
| external/buyer.py、external/model.json | 从 adaptive 导出的独立实现，用于对照 |
| paid.jsonl、views.jsonl | 查看逐题账单和买方观测及动作 |
| board/board.csv、board/scope.json | 查看汇总成绩、市场参数、提交文件哈希及隔离模式 |
| market82/data/profile.json、SHA256SUMS | 识别数据类型和校验运行文件 |

复制一份简化买方再修改。提交目录只允许两个文件，单文件不超过 32 MiB。不要将日志、题库和依赖目录一起提交。

```bash
cp -R starter my_buyer
python3 -B -S -m market82 play --buyer my_buyer --market E --statement my-paid.jsonl
python3 -B -S score_local.py my_buyer --market E --blocks 1 --output my-board
```

## 每一轮决策

买方进程以 `python3 -I -S -B -u buyer.py model.json` 启动。标准输入每行一个 JSON 对象，标准输出只写一行 JSON 动作并立即刷新。调试信息写标准错误。每个新钱包重启进程，不能跨钱包保存状态。

- money、remaining、time 表示余额、剩余任务及题序。task 包含题型与可观测特征。默认不提供题目文本或标准答案。
- options 给出合法订单及顺序。逐个子单检查 inputs、cap 和 offers 内的可用服务、容量与输入输出价格。shops 长度必须与子单数量一致。
- receipts 和 history 保存本题已付回执与路径。根据 choices 和后继 options 决定是否继续。默认没有私人结果反馈。--feedback sample 在抽样与延迟后才提供反馈。

示例动作只说明格式，店铺和路径必须取自当前观测。

```json
{"buy":"pair","shops":["v03","v27"]}
```

不继续采购时可以返回 `{"stop":true}`。提交已有结果的方法见[独立买方示例](../market82/examples/entrant.py)，最简价格策略见[最低报价示例](../market82/examples/lowest.py)。

## 怎样验证自己移植的算法

```bash
python3 -B -S -m market82.standalone adaptive_one one_copy
python3 -B -S interop.py --entrant one_copy adaptive_one
python3 -B -S interop.py --mode smoke --output all-methods.json
```

第一行导出可独立运行的基线。第二行逐步比较外部代码与指定基线，首次动作不一致时以状态码 3 结束，显示制度、席位、轮换和决策位置。新算法当然可以与基线不同，应使用 score_local.py 评测。第三行会跑全部 60 种实现，每种一个钱包。--mode sweep 扩展到六种制度。--mode full 另加四种代表方法的平衡轮换。

## 分解和追加采购贡献了多少

| 方法 | 可预先分解 | 可根据回执追加 |
|---|---|---|
| adaptive_one | 否 | 否 |
| adaptive_decompose | 是 | 否 |
| adaptive_retry | 否 | 是 |
| adaptive | 是 | 是 |

在相同开场、题序、钱包和其他五席策略下逐席替换候选者。其余席位根据新的市场状态响应。同一组题可以重复使用，钱包数不能充当独立题数。多开场区间主要反映开场差异，不能代替对材料来源的重抽样。

Y 为答对数，G 要求答对且全部已付订单履约。U 累计各题部分得分，UG 只保留全链履约题的得分。paid 是每钱包实际支出，单位为模拟微元。先固定相同的预算和制度，再比较 UG、G、支出及相对参照的差值。模拟练习只能验证工程流程。

## 60 种内置策略

下表按实现类组织。名称可直接传给 market82.standalone。完整实现见[策略注册表](../market82/standalone.py)和[构造函数](../market82/buyers.py)。

| 实现类 | 命令行名称 |
|---|---|
| Planner | `adaptive`、`adaptive_decompose`、`adaptive_one`、`adaptive_retry`、`adaptive_myopic`、`dp`、`linucb`、`one`、`patch_only`、`retry_conditional`、`retry_syntax`、`retry_unconditional` |
| Integrated | `integrated`、`with_checks`、`with_rows` |
| Fixed | `cascade`、`execute`、`plan_local`、`table_direct`、`table_fields`、`table_pair`、`table_plan` |
| TierBuyer | `chain` |
| Simple | `affordable`、`avoid`、`champion`、`trainbest` |
| ValueBuyer | `value_00`、`value_10`、`value_01`、`value_11` |
| Recourse | `recourse`、`recourse_one`、`recourse_split`、`recourse_retry`、`recourse_static` |
| InvoiceBuyer | `invoice`、`invoice_private`、`invoice_public`、`invoice_prior`、`invoice_later`、`invoice_one`、`invoice_split`、`invoice_retry`、`invoice_flag` |
| Verify | `verify9_value` |
| RowBuyer | `row_review` |
| Router | `pair_sw`、`pair_sw_value`、`rescue_net` |
| Workload | `remaining`、`remaining_one`、`pooled`、`pooled_one` |
| Rollout | `rollout`、`rollout_all`、`rollout_type`、`rollout_current` |
| Jackknife | `jackknife_split`、`jackknife_family` |
