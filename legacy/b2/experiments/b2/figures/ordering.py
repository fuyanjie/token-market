"""Rank is global within regime. Color encodes rank; signed distances are in score units."""

from figures.style import RANK, INK, DARK, SLATE, WIDTH, plt, label, tr, tint, SEA, rule, heading, rect
from figures.paper import WORLDS
import numpy as np

LABEL = {
    "affordable": ("最低可行报价", "Lowest quote"),
    "avoid": ("规避已披露违约", "Avoid flagged"),
    "champion": ("训练集最优模型", "Best fixed"),
    "one": ("单次规划", "Planned single"),
    "adaptive_one": ("单订单 J00", "Adaptive 00"),
    "adaptive_decompose": ("预先分解 J10", "Adaptive 10"),
    "adaptive_retry": ("追加采购 J01", "Adaptive 01"),
    "adaptive": ("两者均可 J11", "Adaptive 11"),
    "dp": ("预算动态规划", "Wallet DP"),
    "invoice": ("信誉与账单", "Invoice filter"),
    "pair_sw_value": ("加权偏好路由", "Pairwise router"),
    "jackknife_split": ("配对估计分解", "Paired gate"),
    "linucb": ("LinUCB", "LinUCB"),
    "recourse": ("两阶段纠错", "Recourse"),
    "value_11": ("风险调整采购", "Value 11"),
}


def three(f, lang, o):
    T = lambda a, b: tr(lang, a, b)
    z = f.get("rank/f3_ranking.csv")
    pairs = f.get("rank/f3_changes.csv")
    subset = f.get("rank/f3_interactions.csv")
    unique = f.get("rank/stability.csv")
    f.get("rank/equivalence.csv")
    shadow = f.get("shadow/summary.csv")
    assert set(z.method[z.featured == 1]) == set(LABEL)
    nw = int(z.episode.iloc[0])
    n = int(z.n.iloc[0])
    N = z.method.nunique()
    ncol = len(WORLDS)
    fig = plt.figure(figsize=(WIDTH, 5.52))
    title = T("市场治理机制与采购策略的排名稳定性", "Do buyer rankings travel?")
    heading(
        fig,
        "03",
        title,
        T(
            f"固定任务、报价、供给与对手 · {n} 次独立初始化 · 每格 {nw:,} 条轨迹 · 履约约束得分 UG",
            f"Matched tasks, prices, supply and rivals  ·  {n} openings  ·  {nw:,} wallets per cell  ·  strict UG",
        ),
        f.tag,
        lang,
    )
    regnames = [
        T("无监管", "None"),
        T("弱监管", "Weak"),
        T("强监管", "Penalty"),
        T("仅公开", "Notices"),
        T("联合监管", "Joint"),
        T("全履约", "Honor"),
    ]
    left = 0.217
    wd = 0.1232
    gap = 0.016
    xs = [left + (j + 0.5) * wd + (gap if j == 5 else 0) for j in range(ncol)]
    centers = [0.824 - i * 0.0323 for i in range(len(LABEL))]
    label(fig, 0.023, 0.87, T("买方策略", "Policy"), 8.1, SLATE, True)
    for j, e in enumerate(WORLDS):
        label(fig, xs[j], 0.87, e + "  " + regnames[j], 7.45, SEA if j != 5 else SLATE, True, "center")
        g = z[z.market == e].set_index("method")
        assert len(g) == N
        for i, m in enumerate(LABEL):
            r = g.loc[m]
            rank = int(r["rank"])
            delta = abs(r.gap)
            assert np.isclose(delta, g.UG.max() - r.UG)
            color = RANK(((rank - 1) / (N - 1)) ** 0.70)
            rect(fig, xs[j] - wd * 0.489, centers[i] - 0.0154, wd * 0.978, 0.0308, color)
            fg = tint(color)
            label(fig, xs[j] - 0.024, centers[i], str(rank), 7.3, fg, True, "right")
            label(
                fig,
                xs[j] + 0.043,
                centers[i],
                "0.00" if delta < 1e-8 else "−" + f"{delta:.2f}" if delta >= 0.005 else "≈0",
                7.15,
                fg,
                False,
                "right",
            )
            if rank == 1:
                label(fig, xs[j] - 0.046, centers[i], "•", 8.5, fg, True, "center")
    for i, m in enumerate(LABEL):
        col = SEA if 4 <= i < 8 else DARK
        label(fig, 0.023, centers[i], T(*LABEL[m]), 7.85, col, 4 <= i < 8 and lang == "en")
        if i in (3, 7, 9, 12):
            rule(fig, 0.023, centers[i] - 0.01615, 0.208, centers[i] - 0.01615)
    label(
        fig,
        0.023,
        0.335,
        T(
            f"每格依次为排名（共 {N} 种策略）及与本列最高均分的差值。颜色越深，排名越靠前。",
            f"Rank among all {N}, then UG gap to leader. Darker is higher. H is the full-compliance control.",
        ),
        7.16,
        SLATE,
    )
    rule(fig, 0.021, 0.306, 0.98, 0.306)
    label(fig, 0.022, 0.274, T("全部策略对", "All pairs"), 8.0, SEA, True)
    heads = [
        T("可比", "Eligible"),
        T("均值反转", "Flips"),
        T("交互显著", "Changed"),
        T("固定任务", "Both"),
        T("材料重抽", "Crossed"),
        T("秩相关", "Kendall τ"),
    ]
    xx = [0.248, 0.389, 0.531, 0.662, 0.79, 0.931]
    for x, name in zip(xx, heads):
        label(fig, x, 0.274, name, 7.5, SLATE, True, "center")
    rows = []
    for i, (s, t) in enumerate([("A", "D"), ("A", "E"), ("C", "E"), ("D", "E")]):
        y = 0.239 - 0.032 * i
        label(fig, 0.023, y, f"{s} → {t}", 7.7, INK, True)
        r = pairs.query("first==@s and second==@t").iloc[0]
        vals = [r.comparable, r.changed, r.market_interactions, r.market_both, r.cross_both, r.tau]
        for j, (x, v) in enumerate(zip(xx, vals)):
            label(fig, x, y, f"{int(v):,}" if j < 5 else f"{v:.2f}", 7.6, DARK, j in (3, 4), "center")
        rows.append(r)
    rule(fig, 0.021, 0.119, 0.98, 0.119)
    label(
        fig,
        0.022,
        0.084,
        T(
            "固定任务与材料重抽两列统计有证据支持的排名反转。后者同时考虑市场初始化与任务材料的抽样差异。",
            "Flips use means. Changed tests the interaction. Both requires opposite simultaneous signs.",
        ),
        7.11,
        SLATE,
    )
    label(
        fig,
        0.022,
        0.041,
        T(
            "95% 同时置信区间覆盖全部策略对及制度对。交互显著表示分差发生变化，不一定意味着排名反转。",
            "Crossed adds source uncertainty. Simultaneous 95% intervals cover all pairs and regimes.",
        ),
        7.11,
        SLATE,
    )
    a = rows[1]
    de = rows[3]
    ref = shadow.query("first=='D' and second=='E'").iloc[0]
    distinct = unique.query("first=='D' and second=='E' and selection=='distinct'").iloc[0]
    focus = subset.query("first=='A' and second=='E' and m1=='adaptive' and m2=='adaptive_one'").iloc[0]
    alt = T(
        f"按制度分列的排名。A 到 E 的 {int(a.comparable)} 对可比策略中有 {int(a.changed)} 对平均名次翻转，{int(a.market_both)} 对在固定题库下有双端证据，加上换题后有 {int(a.cross_both)} 对。",
        f"Ranks across regimes. A to E shows {int(a.changed)} mean reversals among {int(a.comparable)} comparable pairs. {int(a.market_both)} meet the two-endpoint test, {int(a.cross_both)} with additional source uncertainty.",
    )
    caption = T(
        f"""**图 3　{title}。** P1 双费率，题均预算 650 微元，按请求估值的卖方、每期 6.4 设备秒。每列在完整的 {N} 种策略中按平均全链合格分排序，展示预先指定的 15 行。每格左侧名次，右侧与最高均分的差（分 / 40 题），同分按竞争排名。表下四个制度对预先选定。两端任一均分差绝对值不超过 10⁻⁸ 视为平局，异号统计排除。交互统计覆盖所有 {N * (N - 1) // 2:,} 对。两端均排除零且方向相反才算有证据的反转。对 3,999 个配对重抽样本联合控制所有 {N * (N - 1) // 2:,} 对、六列和 15 个列间交互的最大标准化偏差。换题后为独立重抽开场和同源材料簇，对已实现的序列重加权。

同一 Adaptive 买家的 J11−J00 从 A 的 {focus.d1:+.3f} 变为 E 的 {focus.d2:+.3f}。D 至 E 的 {int(de.changed)} 个异号中，冻结全履约订单清单并只改合规判定时有 {int(ref.same_direction)} 个以相同方向出现。按可见聚合结果去除重复策略后保留 {int(distinct.methods)} 组，D 至 E 尚有 {int(distinct.changed)} / {int(distinct.comparable)} 对异号。以上为已缓存真实推理上的模拟交易。更换评分口径产生的排序变化另表报告。""",
        f"""**Figure 3. {title}** P1, 650 µCNY per arrival, context-dependent sellers, 6.4 device-seconds per period. The fifteen rows are prespecified. The left number is the global competition rank among {N} methods, and the right number is the gap in UG from the best mean per 40 arrivals. The four regime pairs are prespecified. An absolute gap of at most 10⁻⁸ counts as a tie and is omitted when counting reversals. Interaction tests cover all {N * (N - 1) // 2:,} pairs. A supported reversal requires opposite signs with both endpoints excluding zero. A single maximum standardized deviation controls 95% simultaneous intervals over every method pair, six columns and fifteen interactions using 3,999 paired resamples. Crossed results also reweight realized trajectories by linked material clusters.

Adaptive J11 minus J00 moves from {focus.d1:+.3f} in A to {focus.d2:+.3f} in E. Of {int(de.changed)} mean reversals from D to E, {int(ref.same_direction)} survive in the same direction when the honor-market orders are frozen and only compliance is reassessed. Collapsing duplicate observed outcome arrays leaves {int(distinct.methods)} distinct groups, with {int(distinct.changed)} of {int(distinct.comparable)} comparable pairs reversed. Markets are simulated on actual model completions. Changes in grading rules are analyzed separately.""",
    )
    f.finish(fig, lang, alt, caption, o.replace, o.dpi)
