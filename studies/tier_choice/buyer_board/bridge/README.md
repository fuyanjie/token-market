# 降档核验与买方采购

复用任务 1 的联合留出面板。每个条件有 20 场、960 个请求，题目、报价、降档角色、预算和 19 个核验时点固定。各策略独立连续采购，后续余额、订单和回执随选择变化。买方在 macOS 沙箱内只读取可见信息。任务 3 的风险排序逐单更新，最多提示 10 家有证据的店。该评测单独计分，不使用 94 店中场核查榜的名单。

## 三组对照

1. [风险提示](risk.csv)。reputation 为质量加履约声誉，confirmed 在确认降档后避开该店高于 256 的档位，combined 再将异常错答作为避店依据。后者四组均少拿合格答案。true、false 按固定降档角色统计提示店次。local_loss 是同一快照下误避守约报价且替代报价不合格的单数。
2. [对错与档位同时返回](audit.csv)。只凭降档证明避店，按同店历史预期正确率与实际正确值之差优先核验。confirmed 为原抽查，backfill 在未成交时补查最近未核验订单。376 笔正分核验未查出降档。
3. [对错与档位分开返回](split.csv)。所有成交的对错在下一步免费可见，只更新答题能力。每个核验时点从未查订单中优先选已知答错、高于最低档、该店尚无降档证明的订单，同分选最近一单。对照始终选最近未查订单。两组均查满 19 单。及时组档位证明在核验后下一步返回，稀疏组跨境证明以 20% 概率在四步后返回，境内不变。597 笔优先核验中有 143 笔实际降档。

## 读表

audit 和 split 的 0、1 分别为对照和优先核验。good、breach 是合格与违约单数。found 为场内收到降档证明的店次，earlier/later 为两组均发现时首次送达提前或推迟，added/lost 为仅一组发现。reduced 是核验次数减少的店次，其中 zero 为降至零。采购路径也会变，因此次数变化包含成交变化。positive_breach 按实际降档计，包含证明未送达的核验。

delta 是每百原始任务合格份数的配对差，low/high 为 20 个市场的 95% t 区间。三组复用同一题池，属于探索性对照。分开返回组同时增加了可见正确性反馈，跨组差异不能单独归因于核验排序。

## 运行

按[留出协议](../BLIND.md)准备私有目录并完成 joint 评分。在仓库根目录依次运行。逐单记录仅写入私有目录。

```bash
B=studies/tier_choice/buyer_board
D=../procurement-private-01
python "$B/risk_bridge.py" "$D"
python "$B/report_risk.py" "$D"
python "$B/audit_bridge.py" "$D"
python "$B/report_audits.py" "$D"
python "$B/audit_bridge.py" "$D" --split
python "$B/report_audits.py" "$D" --split
```
