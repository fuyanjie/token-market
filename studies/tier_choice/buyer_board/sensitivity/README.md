# 任务 1 · 价格、题序、容量与履约警告

复用联合留出题和同一批 20 个市场。每组 960 个原始任务，合格要求答对且足档。支出单位为模拟积分。公开表只含汇总，题单、市场种子、输出缓存和订单记录由评分端保管。

- [价格对照](prices.csv)包含五条基线、两档预算、两种反馈和五档 7B 同档基价。3B 原价及店铺系数固定。预算不随价格重算。内部精度为 0.00025 积分，原 2 倍价逐单复现。
- [题序对照](order.csv)及[降价配对区间](order_effects.csv)比较宽预算、稀疏反馈下同价相对 1.1 倍价的变化。gsm、math、mixed 分别表示 GSM8K 在前、MATH-500 在前和随机混排。每位买家的题单与同类题内部顺序固定。math 交换分界处两对买家的出场位置，mixed 每场抽一次，两档价格共用。focus 统计原题序中同价丢失合格交付且缺少原先可见的 3B 店降档警告的订单。
- [足档归因](attribution.csv)固定原题序下已购买的服务，用足档缓存核对本可答对的订单。full_cap_correct 减去实际合格份数 good，得到因降档损失的份数。
- [容量与当单扣分](capacity.csv)固定同价。original 每店每十个请求最多接两单，unlimited 不限容量。changed、avoided、local_gain 分别为同一快照下扣分改变选店、净避开违约和净增合格的单数。
- [整场扣分开关](warning.csv)及[混排优势与配对区间](warning_effects.csv)从第一单独立采购，保留正确性反馈。on_minus_off 衡量开启扣分后混排优势增加多少。后续容量、余额及可见回执均随实际成交更新。

数量与支出为累计值。per100 和区间上下限按每百原始任务计算。95% 配对 t 区间反映同一题集在 20 个市场间的波动。本组属于重复使用留出集的探索性分析。

## 运行

按[留出协议](../BLIND.md)准备私有目录并完成 joint 评分。在仓库根目录依次运行。重新抽题和市场会得到另一批结果。

```bash
B=studies/tier_choice/buyer_board
D=../procurement-private-01
for script in price_sweep report_prices order_sweep report_order capacity_sweep warning_sweep; do
  python "$B/$script.py" "$D" || break
done
```
