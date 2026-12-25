# 长题市场复现

单次采购见 [开发榜](buyer_board/README.md)。下列脚本从本目录运行，使用缓存，会重新写入结果文件。每组按列出的顺序执行。

- 历史与两单采购运行 `python run.py`、`python rescue_choice.py`、`python sequential.py`。独立历史低、中档输出在 real_history，高档输出在 ../dual_service/outputs。rescue_choice.py 重建 real_rates.csv。
- 店铺竞争运行 `python competition.py`、`python adaptive.py`、`python continuous.py`、`python continuous_results.py`。
- 自然恢复试用在连续经营之后运行 `python trial.py`、`python trial_results.py`、`python visibility.py`。
- 先警告后证明的压力测试依次运行 `python recovery.py`、`python gaps.py`、`python decay.py`、`python first_audit.py`。两笔指定交易占用原有核验名额并保证回执返回。后续九个完整轮次自由采购。

经营实验按采购请求计分，每题两单。开发榜每题最多一单，未成交也计入分母。
