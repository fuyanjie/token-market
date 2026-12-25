# 任务 1 · 独立留出评测协议

题单、市场种子、缓存和逐单评分由评分端保管。已完成 288 份真实输出与三组本地评分。原开发榜不变。

## 固定设置

沿用五条采购基线、每场 31.5/60 积分、及时/稀疏反馈、19 个核验位置和每题最多一单。主分数为答对且足档的交付数除以全部任务数，乘 100。对照重点为履约声誉相对历史质量的配对差值。

| 面板 | 题目 | 市场 |
|---|---|---|
| questions | 留出题 | 原 20 场 |
| market | 开发题 | 新 20 场 |
| joint（主评测） | 留出题 | 新 20 场 |

每场 28 道 GSM8K、20 道 MATH-500，沿用原题源顺序。抽取整数答案题，MATH-500 等级至少为 3。按编号及规范化文本剔除开发题和双模型池全部 192 题。新市场使用同一七国配置中的 48 家店，重新分配外显店号、价格系数和每型号六家可降档店，重新抽取核验位置。场内店号稳定。

## 评分端

从仓库根目录操作。prepare 仅用于首次创建仓库外的私有目录，已有题单不重抽。评分端保管题单、种子和缓存。按原 data/tier_contracts 格式提供 3B.jsonl、7B.jsonl，各含每题 256、512、1024 三档真实输出。模型名、提示词、题号、标准答案和档位须匹配。

```bash
python studies/tier_choice/buyer_board/blind.py prepare ../procurement-private-01
python studies/tier_choice/buyer_board/blind.py check ../procurement-private-01
python studies/tier_choice/buyer_board/blind.py score ../procurement-private-01 --panel joint
```

score 默认评五条基线。各面板独立保存逐单、逐场、汇总和 paired.csv。配对差值为每百任务合格份数之差，95% t 区间以 20 个市场为单位，只反映同一题集下的市场波动。

## 外部策略

score 加 --external 后，评分端每步向标准输出发送一行 JSON，从标准输入读取报价列表的零起始索引或 null（放弃）。可见字段包括 step、buyer、country、question、difficulty、balance、offers 和已送达 receipts。店号在报价和回执中一致。外部成绩写入 custom_ 前缀文件。策略在 step 为 0 时清空跨场状态。

## 范围

题源公开，留出表示未用于这两套项目题池，不保证模型训练中未见。正式托管时须在独立环境运行冻结的策略，每场重置，不提供原始题库、评分文件或跨场反馈。标准输入输出接口本身不隔离文件系统。先完成联合盲测，再开放诊断面板成绩。

本地五条无状态基线通过 macOS 沙箱子进程评分，禁止文件读写和网络访问，启动时验证题单、种子、缓存和逐单成绩不可读。此隔离仅覆盖内置基线。运行 report_blind.py 并传入私有目录可汇总三个面板的配对差值。

## 公开成绩

[新题＋新市场](heldout/joint.csv) · [只换题](heldout/questions.csv) · [只换市场](heldout/market.csv) · [配对区间](heldout/comparison.csv) · [联合组订单归因](heldout/attribution.csv)

五策略表中数量和支出均为每场均值，per100 为每百原始任务合格份数。归因表按是否换店、换型号或换购买档位及前后交付状态分组。宽预算及时组中，106 单从降档转为足档，21 单反向变化。14 次合格损失分布在 10 道题，其中 5 道跨场净亏。

## 准备自己的留出缓存

重新运行 prepare 会生成另一批题和市场，无法逐单重现私有批次。推理端只需题单和本地 Qwen2.5-Instruct 权重。在题单目录放入仓库的 configs/default.yaml，令 PYTHONPATH 指向仓库根目录。对 3B、7B 分别运行 generate.py，参数依次为型号、权重目录、分片编号（0、1、2）及三个上限 256 512 1024。每片 16 题，CPU bfloat16 贪心解码。回到仓库根目录运行下列命令合并并校验分片。

```bash
PYTHONPATH=. python studies/tier_choice/buyer_board/merge.py ../procurement-private-01
```

内置基线评分需 macOS。依次运行 joint、questions、market 三个面板，再运行 report_blind.py 生成配对区间和匿名归因表。
