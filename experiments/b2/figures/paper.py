"""Draw the four-Qwen development figures with python -m figures.paper."""
from figures.style import (
    ROOT,
    INK,
    DARK,
    SLATE,
    SEA,
    BLUE,
    RED,
    MUTED,
    WIDTH,
    AMBITION,
    label,
    rule,
    heading,
    tr,
    checkpoint,
    context,
    plt,
    Line2D,
    Rectangle,
)
import numpy as np, pandas as pd
import argparse
from pathlib import Path

MODES = ("swap", "downgrade", "theft")
ACCESS = ("10-00", "01-00", "11-00")
POL = ("adaptive_decompose", "adaptive_retry", "adaptive")
CATS = ("all", "tanq", "fan", "bundle", "paper")
ALL = ("mu", "fan", "fin", "wiki", "tat", "bundle", "sql", "live", "paper", "tanq")
LABELS = {
    "mu": "MuSiQue",
    "fan": "FanOutQA",
    "fin": "FinQA",
    "wiki": "2Wiki",
    "tat": "TAT-QA",
    "bundle": "TAT-QA × 6",
    "sql": "WikiSQL",
    "live": "LiveSum",
    "paper": "Qasper",
    "tanq": "TANQ",
}
STYLE = [(BLUE, "o", (0, (3.3, 1.5))), (RED, "^", (0, (5, 1.6, 1, 1.6))), (SEA, "s", "-")]
WORLDS = list("ABCDEH")
TODAY = "2026-12-17"


class Exhibit:
    def __init__(self, tag, number, out=None):
        assert tag in ("pilot_develop", "b2_develop", "b2_confirm")
        self.tag = tag
        self.name = number
        self.root = (Path(out) if out else ROOT / "output" / "figures" / tag) / number
        self.inputs = ROOT / "data" / number
        self.sources = []

    def get(self, file, suffix=""):
        name = Path(file).name
        if name in [f.name for f in self.sources]:
            name = Path(file).parent.name + "_" + name
        target = self.inputs / name
        assert target.is_file()
        if target not in self.sources:
            self.sources.append(target)
        return pd.read_csv(target, keep_default_na=False, na_values=[""])

    def finish(self, fig, lang, alt, caption, overwrite, dpi):
        checkpoint(fig, self.root, self.name, lang, self.tag, self.sources, alt, dpi, overwrite)
        tip = f"python -m figures.paper --fig {self.name} --replace"
        cap = (
            caption
            + "\n\n"
            + tr(lang, "图像替代说明", "Alt text")
            + "\n\n"
            + alt
            + "\n\n"
            + tr(lang, "从随图源表重绘", "Rebuild from the supplied tables")
            + "\n\n"
            + chr(96)
            + tip
            + chr(96)
            + "\n"
        )
        (self.root / f"caption_{lang}.md").write_text(cap, encoding="utf-8")


def rowtab(f, x, y, labels, sz=7.5, color=INK, ha="center"):
    for a, b in zip(x, labels):
        label(f, a, y, b, sz, color, False, ha)


def key(f, x, y, text, color, ls="-", marker=None):
    f.add_artist(Line2D([x, x + 0.044], [y, y], transform=f.transFigure, color=color, lw=1.4, ls=ls))
    if marker:
        f.add_artist(
            Line2D([x + 0.022], [y], transform=f.transFigure, color=color, ms=3.7, marker=marker, lw=0)
        )
    label(f, x + 0.052, y, text, 7.45, INK)


def num(x):
    return f"{x:,.1f}".replace("-", "−")


def pct(x):
    return "—" if not np.isfinite(x) else f"{x * 100:.1f}%"


def one(f, lang, o):
    T = lambda a, b: tr(lang, a, b)
    z = f.get("f1_surface.csv", "_cluster")
    bounds = f.get("f1_zero.csv", "_cluster")
    p = f.get("operation/stages.csv", "_all")
    f.get("operation/late_minus_early.csv", "_all")
    f.get("f1_estimates.csv", "_cluster")
    z = z[z.source == "basket"]
    title = T("计算成本与审计概率对卖方履约决策的影响", "When does breach pay?")
    blocks = int(z.blocks.iloc[0])
    fig = plt.figure(figsize=(WIDTH, 4.25))
    heading(
        fig,
        "01",
        title,
        T(
            f"固定全履约订单 · {blocks} 次独立初始化 · 条件检出率 90% · 罚款为服务费的 3 倍 · 不公开",
            f"Matched orders from {blocks} openings  ·  90% detection  ·  3× service invoice if caught  ·  no public notices",
        ),
        f.tag,
        lang,
    )
    key(fig, 0.026, 0.841, T("预测盈亏边界", "Forecast zero"), DARK, (0, (3, 1.6)))
    key(fig, 0.262, 0.841, T("事后盈亏边界", "Realized-cost zero"), RED)
    fig.add_artist(
        Rectangle(
            (0.553, 0.826), 0.036, 0.029, transform=fig.transFigure, color=RED, alpha=0.19, linewidth=0
        )
    )
    label(fig, 0.596, 0.841, T("实线的 95% 同时置信带", "95% simultaneous band"), 7.4)
    fig.add_artist(
        Rectangle(
            (0.846, 0.825), 0.021, 0.033, transform=fig.transFigure, fill=False, lw=1.25, edgecolor=RED
        )
    )
    label(fig, 0.876, 0.841, T("参照条件", "Anchor"), 7.4)
    xs = [0.088, 0.401, 0.714]
    wd = 0.264
    data = []
    for j, mode in enumerate(MODES):
        g = z[z["mode"] == mode]
        r = bounds.query("source=='basket' and mode==@mode").sort_values("cost")
        ref = g.query("audit==0.10 and cost==60").iloc[0]
        a = p.query("stage=='measure' and market=='C' and rule=='history' and role==@mode").iloc[0]
        assert ref.n > 0 and len(g) == 81
        data.append((ref, a))
        x = xs[j]
        av = fig.add_axes([x, 0.353, wd, 0.368])
        txt = [
            T("未授权模型替换", "Substitution"),
            T("未授权降低输出上限", "Secret cap"),
            T("输出截断与最低计费量", "Cut + billing floor"),
        ][j]
        label(fig, x, 0.782, chr(97 + j), 8.9, SEA, True)
        label(fig, x + 0.026, 0.782, txt, 8.55, INK, lang == "en")
        label(
            fig,
            x + 0.026,
            0.746,
            T(
                f"纳入订单 {int(ref.n):,} / {int(ref.n_all):,} 笔",
                f"Supported {int(ref.n):,} of {int(ref.n_all):,}",
            ),
            7.2,
            MUTED,
        )
        M = g.pivot(index="cost", columns="audit", values="attempt")
        assert M.index.tolist() == list(range(0, 161, 20))
        A = av.pcolormesh(
            100 * M.columns.to_numpy(),
            M.index.to_numpy(),
            M.to_numpy(),
            shading="nearest",
            cmap=AMBITION,
            vmin=0,
            vmax=1,
            edgecolors="#ffffff",
            linewidth=0.27,
            rasterized=False,
        )
        v = r.cost.to_numpy()
        av.fill_betweenx(v, 100 * r.obs_sim_lo, 100 * r.obs_sim_hi, color=RED, alpha=0.19, zorder=3, lw=0)
        av.plot(100 * r.empirical, v, color="white", lw=2.6, zorder=4)
        av.plot(100 * r.empirical, v, color=RED, lw=1.4, zorder=5)
        av.plot(100 * r.expected, v, color="white", lw=2.5, ls=(0, (2.5, 1.75)), zorder=6)
        av.plot(100 * r.expected, v, color=DARK, lw=1.18, ls=(0, (2.5, 1.75)), zorder=7)
        for offset, ec, lw in [(0, "white", 2.4), (0.05, RED, 1.15)]:
            av.add_patch(
                Rectangle(
                    (8.75 + offset, 50 + offset * 8),
                    2.5 - offset * 2,
                    20 - offset * 16,
                    fill=False,
                    ec=ec,
                    lw=lw,
                    zorder=10,
                )
            )
        av.set(xlim=(-1.25, 21.25), ylim=(-10, 170), xticks=range(0, 21, 5), yticks=range(0, 161, 40))
        if j == 0:
            av.set_ylabel(
                T("计算成本（微元 / 设备秒）", "Cost (µCNY / device s)"), fontsize=7.7, labelpad=2
            )
        av.tick_params(labelsize=7.4, pad=2.3)
    label(fig, 0.02, 0.275, T("审计概率（%）", "Audit probability (%)"), 7.6, SLATE)
    label(fig, 0.43, 0.275, T("违约选择率", "Breach action"), 7.6, INK, False, "right")
    ca = fig.add_axes([0.448, 0.264, 0.51, 0.026])
    bar = fig.colorbar(A, cax=ca, orientation="horizontal", ticks=[0, 0.25, 0.5, 0.75, 1.0])
    bar.solids.set_rasterized(False)
    bar.solids.set_edgecolor("face")
    bar.outline.set_visible(False)
    bar.ax.tick_params(labelsize=7.1, pad=1.8)
    ca.set_xticklabels(["0", "25", "50", "75", "100%"])
    rule(fig, 0.02, 0.213, 0.98, 0.213)
    labels = [
        T("违约 / 截断 / 超额计费", "Action / cut / overbill"),
        T("每期利润变化（微元）", "Profit Δ / slot (µCNY)"),
        T("停止探索后违约率", "Exploration off"),
    ]
    centers = [0.358, 0.602, 0.855]
    for i, (y, values) in enumerate(
        [
            (0.179, [f"{pct(z.attempt)} / {pct(z.cut)} / {pct(z.over)}" for z, a in data]),
            (0.136, [num(z.increment_per_slot) for z, a in data]),
            (0.094, [f"{pct(a.attempt_rate)}  (n={int(a.sales):,})" for z, a in data]),
        ]
    ):
        label(fig, 0.022, y, labels[i], 7.25, SLATE)
        rowtab(fig, centers, y, values, 7.18 if i != 1 else 7.6, DARK)
    rule(fig, 0.02, 0.065, 0.98, 0.065)
    label(
        fig,
        0.022,
        0.031,
        T(
            "红框为每设备秒 60 微元、审计概率 10%。末行采用历史平均利润决策，其他行按请求估计利润。",
            "At 60 µCNY/s and 10% audits. Only the bottom row uses history learners in continuing markets.",
        ),
        7.25,
        MUTED,
    )
    details = " / ".join(pct(z.attempt) for z, a in data)
    alt = T(
        "从左到右为换模、未授权降低输出上限、截短和计费下限。横轴抽检率，纵轴设备每秒成本，颜色越深表示采用动作的订单越多。锚点比例依次为 "
        + details
        + "。",
        "Three heatmaps of matched action rates against audit probability and the price of a device-second. Anchor rates for substitution, cap reduction and truncation with a billing floor are "
        + details
        + ".",
    )
    cap = T(
        f"""**图 1　{title}。** 取全履约市场的成交清单，固定真实请求、同一刊价、技术模型、对手和到达。每格只改变设备时间单价与核验概率。每笔在训练样本上估值，预期边际利润严格为正才采用动作，无随机探索。分母是同类具备技术资格、训练时有至少六个材料簇支撑的订单。面板上沿依次给出纳入数与全部可行数。票款不含跨境费。颜色表示选择率，零利润线表示对全组都执行该行为相对都守约的平均预期利润差归零，两者含义不同。

虚线基于成交前可知的训练长度分布。实线按同一请求两种真实交付、实测设备时间回归和期望罚款计算，色带为 {blocks} 个独立开场、3,999 次成组配对重抽的 95% 同时区间，覆盖两套订单分布、三种动作与九档成本。跨材料重抽另列。网格两侧不外推。框内指标的截短、多收都以该面板纳入数为分母。利润变化用模拟抽检的实现金额，每期加总这一角色所有纳入订单相对全守约的增量。最后一行来自另行预热的历史均值卖方，按其全部实际销售计数。成交数少与持续漂移均不支持均衡解释。""",
        f"""**Figure 1. {title}** Frozen orders from a full-performance market. All cell values are simulated decisions on measured replies at the same P1 quote. A context-conditioned policy chooses an action only when its estimated incremental profit is positive. Denominators include eligible orders with support from at least six training material clusters. Headers show supported and total eligible counts. The color scale measures decisions. The lines locate zero average profit from universal deviation versus honoring all matched requests, not a 50% choice threshold.

Dashed curves use ex ante lengths. Solid curves use observed replies and fitted service time, integrating over detection. Shading is a 95% simultaneous band from 3,999 paired draws of {blocks} openings over two order populations, three actions and nine cost levels. Crossed material resampling is separate. No extrapolation. Action, cut and overbilling fractions share the denominator shown above each panel. The change per slot uses realized simulated sanctions and sums the increments across supported trades. The bottom row is a separate continuing-business intervention with exploration disabled. No convergence or real provider malpractice is implied.""",
    )
    f.finish(fig, lang, alt, cap, o.replace, o.dpi)


def run():
    p = argparse.ArgumentParser()
    p.add_argument("--fig", nargs="+", choices=["f1","f2","f3"], default=["f1","f2","f3"])
    p.add_argument("--lang", nargs="+", choices=["zh","en"], default=["zh"])
    p.add_argument("--replace", action="store_true")
    p.add_argument("--output", default=None)
    a = p.parse_args()
    a.dpi = 600
    from figures.boundary import two
    from figures.ordering import three
    with context():
        for name in a.fig:
            for lang in a.lang:
                func = {"f1": one, "f2": two, "f3": three}[name]
                func(Exhibit("pilot_develop", name, a.output), lang, a)


if __name__ == "__main__":
    run()
