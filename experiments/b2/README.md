# 复核三张科学发现图

本地四模型开发版，包含 15 张已聚合的 CSV、绘图程序、字体与字体许可。所有命令从本目录执行。无需 API、GPU 或原始回答。

## 只核对数值

```bash
python3 -IB verify.py
```

脚本先检查 15 个文件的 SHA-256，再核对以下量。

| 图 | 由什么计算 | 应得到的结果 |
|---|---|---|
| [卖方履约](data/f1/f1_surface.csv) | 固定每设备秒成本 60 微元，模型替换决策数除以符合条件的订单数 | 不审计 1,968/2,120，审计 10% 时 431/2,120 |
| [多阶段采购](data/f2/differences.csv) | 自适应策略的 J11 与 J00 每 40 题差值乘 2.5 | 风险 10% 时每百题 −0.546 分，95% 同时置信带约为 [−3.987, 2.895] |
| [排名稳定性](data/f3/f3_changes.csv) | 在 [60 种策略的均分](data/f3/f3_ranking.csv) 上逐对比较 D 和 E，再用[成对区间](data/f3/f3_interactions.csv)检验方向 | 1,770 对中 1,738 对可比，446 对均值反转，固定任务时 21 对有统计支持，材料重抽后 0 对 |

这里复核的是聚合结果及其展示。置信区间端点来自已保存的重抽样统计表。重新估计这些区间需要另一套匿名充分统计量和抽样程序，不能把从 CSV 重绘解释为重新运行全部实验。

## 重绘专业图

在单独的 Python 3.13 环境中安装 [绘图依赖](requirements.txt)。首次运行会在 tmp 中生成字体缓存。无需安装根目录的历史软件包。

```bash
python3 -m pip install -r requirements.txt
python3 -B -m figures.paper
```

默认生成中文 PNG、SVG、PDF、图注及来源校验摘要，路径为 output/figures/pilot_develop/f1 至 f3。单独重绘可用 `python3 -B -m figures.paper --fig f2 --output new_view`。若目标已存在，另选目录或显式使用 `--replace`。不同系统的字体渲染可能产生二进制差异，应以源表与数值为准。

[首页](../../README.md) · [材料获取](../../access/BUILD.md) · [Noto Sans SC 字体许可](figures/fonts/OFL.txt)
