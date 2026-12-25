"""Wallet-wide permission effects. Labels always retain the denominator of the horizontal and vertical axes."""

import numpy as np
from matplotlib.ticker import MaxNLocator, FuncFormatter
import pandas as pd
from figures.style import (
    INK,
    SLATE,
    DARK,
    MUTED,
    SEA,
    BLUE,
    RED,
    LINE,
    WIDTH,
    plt,
    label,
    heading,
    tr,
    rule,
)
from figures.paper import CATS, LABELS, STYLE, ACCESS, WORLDS, key, ALL
import json


def data(f, main, tag, group, algorithm):
    df = f.get(f"{tag}/{group}/differences.csv")
    roots = f.get(f"{tag}/{group}/zeros.csv")
    select = lambda a: a[a.family.eq(algorithm) & a.contrast.isin(ACCESS)].copy()
    x = select(df)
    assert len(x) == 11 * 11 * 3, (len(x), tag)
    points = select(f.get("rank/primary/differences.csv"))
    ref = f.get("f1_risk.csv", "_cluster").query("source=='direct' and cost==60")
    assert len(ref) == 5
    ref = pd.concat([ref, pd.DataFrame([dict(risk=0, market="H", lo=0, hi=0)])])
    obs = points[(points.kind == "all") & (points.contrast == "11-00")].drop(columns="risk")
    obs = obs.merge(
        ref[["market", "risk", "lo", "hi"]].rename(columns={"lo": "risk_low", "hi": "risk_high"}),
        on="market",
        validate="1:1",
    ).set_index("market")
    if main:
        chosen = roots.kind.isin(CATS) & roots.contrast.isin(ACCESS)
        assert roots.loc[chosen, "primary_changes"].notna().all()
        roots.loc[chosen, "supported_changes"] = roots.loc[chosen, "primary_changes"]
        roots.loc[chosen, "supported_brackets"] = roots.loc[chosen, "primary_brackets"]
    return x, select(roots), obs


def guide(fig, lang, y):
    T = lambda a, b: tr(lang, a, b)
    for x, name, (color, marker, style) in zip(
        (0.028, 0.238, 0.461),
        [
            T("预先分解 J10", "Split  J10"),
            T("追加采购 J01", "Rescue  J01"),
            T("两者均可 J11", "Both  J11"),
        ],
        STYLE,
    ):
        key(fig, x, y, name, color, style, marker)
    label(fig, 0.98, y, T("阴影为 95% 同时置信带", "95% simultaneous bands"), 7.5, SLATE, False, "right")


def axstyle(ax, low, hi, rate=100):
    lo = min(low, 0)
    upper = max(hi, 0)
    gap = upper - lo
    if gap < 1.0e-7:
        lo, upper, gap = -0.25, 0.25, 0.5
    margin = gap * 0.11
    ax.set_ylim(lo - margin, upper + margin)
    ax.set_xlim(-rate * 0.025, rate * 1.025)
    ax.set_xticks(np.arange(0, 101, 25) if rate == 100 else np.linspace(0, rate, 4))
    fmt = lambda v, pos: f"{v:.2f}".rstrip("0").rstrip(".").replace("-", "−") if abs(v) > 1e-6 else "0"
    ax.xaxis.set_major_formatter(FuncFormatter(fmt))
    ax.yaxis.set_major_formatter(FuncFormatter(fmt))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10], min_n_ticks=3))
    ax.tick_params(labelsize=7.1, pad=2.4)
    ax.axhline(0, lw=0.85, color=INK, zorder=2)
    ax.grid(axis="y", lw=0.45, color=LINE, zorder=0)
    ax.set_axisbelow(True)


def body(fig, ax, df, root, k, lang, letter, position, w, h, ci):
    T = lambda a, b: tr(lang, a, b)
    x, y = position
    part = df[df.kind.eq(k)]
    assert len(part) == 33
    ll, hh = ci + "_lo", ci + "_hi"
    lx, ux = "cross_" + ll, "cross_" + hh
    axstyle(ax, part[lx].min(), part[ux].max())
    label(fig, x, y + h + 0.127 / fig.get_figheight(), letter, 8.9, SEA, True)
    label(
        fig,
        x + 0.025,
        y + h + 0.127 / fig.get_figheight(),
        T("总体得分", "Whole wallet") if k == "all" else LABELS[k],
        8.6,
        DARK,
        True,
    )
    txt = T("全部任务", "All arrivals") if k == "all" else T("题型贡献", "Contribution")
    label(fig, x + w, y + h + 0.127 / fig.get_figheight(), txt, 7.0, MUTED, False, "right")
    obs = []
    for i, (method, (color, mt, st)) in enumerate(zip(ACCESS, STYLE)):
        m = part[part.contrast == method].sort_values("risk")
        a, b, c, d = map(lambda v: v.to_numpy(), (m.risk * 100, m.value, m[lx], m[ux]))
        assert np.isfinite(a + b + c + d).all()
        obs.append(b)
        ax.fill_between(a, c, d, alpha=0.11, color=color, lw=0, zorder=1)
        # Distinct marker sizes leave a visible trace of perfectly superposed policies.
        ax.plot(
            a,
            b,
            color=color,
            lw=(1.28 if i != 2 else 1.63),
            ls=st,
            marker=mt,
            ms=[4.9, 3.8, 2.8][i],
            mew=0.78,
            mfc="white" if i != 2 else color,
            mec=color,
            zorder=3 + i,
        )
        for xx, yy, down, up in zip(a, b, c, d):
            if down > 1e-9 or up < -1e-9:
                ax.plot(xx, yy, "o", markersize=6.4, mfc="none", mew=0.7, mec=INK, zorder=6)
        # Use the same simultaneous family as the band in this panel.
        valid = root[(root.kind == k) & (root.contrast == method)].iloc[0]
        for q, finish, sign in json.loads(valid.supported_brackets):
            yl = 0.94 - i * 0.064
            ax.plot(
                [q * 100, finish * 100],
                [yl, yl],
                transform=ax.get_xaxis_transform(),
                lw=1.6,
                c=color,
                marker="|",
                ms=3.1,
                zorder=9,
            )
    if np.abs(obs).max() < 1e-9:
        ax.text(
            0.5,
            0.80,
            T("三项差值均为零", "All three contrasts are zero"),
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=7.25,
            color=MUTED,
        )
    elif np.allclose(obs[0], obs[2]) or np.allclose(obs[1], obs[2]) or np.allclose(obs[0], obs[1]):
        s = (
            "J10 = J11"
            if np.allclose(obs[0], obs[2])
            else "J01 = J11"
            if np.allclose(obs[1], obs[2])
            else "J10 = J01"
        )
        # Record overlapping lines next to panel, not a third 'policy wins' annotation.
        tx = 0.98
        ty = 0.91 if ax.get_ylim()[1] > 0.3 * (ax.get_ylim()[1] - ax.get_ylim()[0]) else 0.13
        ax.text(
            tx,
            ty,
            s,
            transform=ax.transAxes,
            fontsize=6.99,
            color=SLATE,
            ha="right",
            va="center",
            bbox=dict(fc="white", ec="none", alpha=0.75, pad=1.2),
        )


def actual(fig, ax, obs, lang, position, w, h):
    T = lambda a, b: tr(lang, a, b)
    x, y = position
    height = fig.get_figheight()
    label(fig, x, y + h + 0.127 / height, "f", 8.9, SEA, True)
    label(fig, x + 0.025, y + h + 0.127 / height, T("模拟市场", "Live markets"), 8.6, DARK, True)
    label(fig, x + w, y + h + 0.127 / height, T("总体 J11−J00", "J11−J00"), 7.15, SLATE, False, "right")
    rate = 15 * max(1, int(np.ceil(obs.risk_high.max() * 100 / 15)))
    axstyle(ax, obs.cross_primary_lo.min(), obs.cross_primary_hi.max(), rate)
    colors = [INK, BLUE, RED, INK, RED, MUTED]
    markers = ["o", "D", "o", "s", "s", "^"]
    for i, e in enumerate(WORLDS):
        r = obs.loc[e]
        abbr = e
        xx = r.risk * 100
        yy = r.value
        color = colors[i]
        ax.errorbar(
            xx,
            yy,
            xerr=[[xx - 100 * r.risk_low], [100 * r.risk_high - xx]],
            yerr=[[yy - r.cross_primary_lo], [r.cross_primary_hi - yy]],
            elinewidth=0.82,
            capsize=2.0,
            capthick=0.77,
            color=color,
            alpha=0.70,
            zorder=2,
        )
        ax.plot(
            xx,
            yy,
            marker=markers[i],
            ms=5.6 if i in (0, 2) else 4.4,
            mew=0.95,
            mfc="white" if i in (0, 2) else color,
            color=color,
            zorder=5,
        )
        off = {"A": (-7, -6), "B": (-7, 6), "C": (-8, -5), "D": (7, 6), "E": (8, 6), "H": (7, 6)}
        ax.annotate(
            abbr,
            xy=(xx, yy),
            xytext=off[e],
            textcoords="offset points",
            ha="center",
            va="center",
            fontsize=7.15,
            color=color,
            bbox=dict(boxstyle="square,pad=0.17", fc="white", alpha=0.88, ec="none"),
            fontweight="bold",
            zorder=9,
        )


def two(f, lang, o):
    T = lambda a, b: tr(lang, a, b)
    supplement = f.name.startswith("s")
    algorithm = "value" if f.name == "s_value" else "adaptive"
    group = "P1"
    tag = "slope"
    if f.name.startswith("s_ratio"):
        group = f.name.split("_")[-1]
        tag = "ratio"
    x, roots, obs = data(f, not supplement, tag, group, algorithm)
    kind = tuple(ALL) if supplement else CATS
    h = 8.20 if supplement else 4.74
    fig = plt.figure(figsize=(WIDTH, h))
    blocks = int(x.blocks.iloc[0])
    nw = int(x.wallets_per_method.iloc[0])
    name = {"adaptive": "Adaptive", "value": "Value"}[algorithm]
    title = T("不同违约风险下多阶段采购的增量收益", "When do extra orders pay?")
    if supplement:
        title = (
            T("费率对照下的题型贡献", "Contributions by tariff")
            if tag == "ratio"
            else T("十类任务的整本贡献", "Contributions by task")
        )
    heading(
        fig,
        "02" if not supplement else "S2",
        title,
        T(
            f"{name} · {group} · 题均 650 微元 · {blocks} 次初始化 · 每策略每点 {nw:,} 条轨迹 · 单订单基线 J00",
            f"{name} · {group} · 650 µCNY/task · {blocks} openings · {nw:,} wallets per policy per point · relative to J00",
        ),
        f.tag,
        lang,
    )
    guide(fig, lang, 1 - 0.651 / h)
    row_count = 5 if supplement else 2
    col_count = 2 if supplement else 3
    wd = 0.395 if supplement else 0.252
    xs = [0.105, 0.577] if supplement else [0.091, 0.407, 0.722]
    top = 1 - 0.997 / h
    bottom = 0.81 / h if not supplement else 0.59 / h
    gap = 0.527 / h
    ht = (top - bottom - gap * (row_count - 1)) / row_count
    for j in range(len(kind) + (not supplement)):
        y = top - (ht + gap) * (j // col_count) - ht
        xx = xs[j % col_count]
        place = [xx, y, wd, ht]
        ax = fig.add_axes(place)
        if j < len(kind):
            body(
                fig,
                ax,
                x,
                roots,
                kind[j],
                lang,
                chr(97 + j),
                (xx, y),
                wd,
                ht,
                "sim" if supplement else "primary",
            )
        else:
            actual(fig, ax, obs, lang, (xx, y), wd, ht)
    label(
        fig,
        0.018,
        (top + bottom) / 2,
        T("每 100 份任务的得分差 ΔUG", "ΔUG per 100 arrivals"),
        8.05,
        SLATE,
        False,
        "center",
        rotation=90,
    )
    if supplement:
        label(
            fig,
            0.52,
            0.30 / h,
            T("外生单笔违约概率（%）", "Assigned breach probability per order (%)"),
            7.9,
            INK,
            False,
            "center",
        )
    else:
        label(
            fig,
            0.365,
            0.514 / h,
            T("a–e   外生单笔违约概率（%）", "a–e   Assigned risk per order (%)"),
            7.6,
            SLATE,
            False,
            "center",
        )
        label(
            fig,
            0.85,
            0.514 / h,
            T("f   参考订单违约率（%）", "f   Reference risk (%)"),
            7.6,
            SLATE,
            False,
            "center",
        )
        rule(fig, 0.021, 0.422 / h, 0.98, 0.422 / h)
        label(
            fig,
            0.027,
            0.285 / h,
            T(
                "零线上方表示得分高于单订单基线。黑圈表示置信带不含零。仅当正负差异均有统计支持时标注交点范围。",
                "Above zero favors more permissions. Rings exclude zero. A bracket requires support on both sides.",
            ),
            7.23,
            SLATE,
        )
        label(
            fig,
            0.027,
            0.115 / h,
            T(
                "f 使用统一参考订单估计风险。A 无监管，B 弱监管，C 强监管，D 仅公开，E 联合监管，H 全履约。",
                "f uses common probes. A none, B weak, C penalty, D notices, E joint, H all contracts honored.",
            ),
            7.23,
            SLATE,
        )
    if supplement:
        label(
            fig,
            0.02,
            0.102 / h,
            T(
                "纵轴按完整钱包折算，十类贡献相加等于整体差。",
                "The ten contributions sum to the whole-wallet effect.",
            ),
            7.3,
            SLATE,
        )
    support = roots[roots.kind.isin(kind)]
    n = int((support.supported_changes > 0).sum())
    flat = int((support.varying == 0).sum())
    count = len(support)
    alt = T(
        f"每条线比较一种权限与 J00，风险从 0 到 100%。{count} 条曲线中，{n} 条有同时带支持的变号，{flat} 条所有网格点上得分均无观测差异。",
        f"Contrasts with J00 over 0–100% assigned breach risk. {n} of {count} curves have a supported sign change and {flat} have no observed score differences at any grid point.",
    )
    details = T(
        "另图 f 按同一批可行直接订单测量变更制度后的风险，横向为开场重抽的 95% 点区间，纵向为钱包差的同时区间。该面板允许选择和后续供需响应，不能将其横向关系解释成外生风险效应。"
        if not supplement
        else "",
        "Panel f maps regimes onto a shared panel of feasible direct probes. Horizontal bars are pointwise opening intervals, vertical bars are simultaneous wallet intervals. Live demand and supply respond, so this scatter is not a randomized comparison of x coordinates."
        if not supplement
        else "",
    )
    if supplement:
        details = T(
            "本页属于费率子实验，请只在相同的开场与轮换内比较 P0、P1、R1、R4 和 R8。完整主实验的 P1 估计另列。"
            if tag == "ratio"
            else "本页是完整轮换下的全部任务型。费率子实验有自己的 P1 对照。",
            "Use the P1 control from the same reduced schedule for P0, P1, R1, R4 and R8."
            if tag == "ratio"
            else "This page covers all task types on the full schedule. The tariff study has a separate P1 control.",
        )
    cap = T(
        f"""**图 2　{title}。** {name}，{group}，每份合同上限 256 个生成 token，钱包起始 26,000 微元，整题所有已付合约都须合规。每一开场用同一组原题、题序、店位和外生抽签，先固定报价和技术成本，再在每笔可行交易中独立注入违约概率。三条线从各自权限重新选择采购方案，与可直接请求、带计划作答或调用相同本地工具的 J00 相比。所有到达任务都计分，包括放弃与未收尾。使用真实交付和模拟账本。曲线没有拟合，连线只供阅读。每点 {nw:,} 本钱包，{blocks} 个独立开场。

纵轴为每 100 份全体到达任务的严格合格分变化。题型面板为该类的加性贡献，每类 24 题，每本有 4 题。换回 40 题原始分乘 0.4，比较每 100 份同类题乘 10。阴影为开场和同源材料交叉配对重抽 3,999 次，取主要对比全网格的 95% 同时置信带。主图覆盖整本加四类预定任务、三种权限对比及 11 个风险点，附图覆盖各题型及全部六个对比。零变异表示该样本未见差异。黑圈和变号横线仅在区间支持时出现。区间不含模型重推理或全新市场生成机制的不确定性。{details}""",
        f"""**Figure 2. {title}** {name} under {group}. Each wallet starts with 26,000 µCNY and each order allows 256 generated tokens. A strict grade requires compliance on every paid dependency, including unused calls. Order-level risk varies under fixed prices and technology. Each policy reconsiders its purchases under the permitted menu. Effects are relative to J00, which permits a single direct or planned response and the same local tools. All arrivals, including abandoned tasks, count. Observed completions enter simulated contracts. Lines connect measured points without smoothing. There are {nw:,} wallets per point per policy and {blocks} independent openings.

The vertical scale is the change in qualified score per 100 total arrivals. Task panels contribute additively to the wallet. Multiply by 0.4 for a 40-task wallet or by 10 for a within-type effect per 100. Shading uses 3,999 paired, crossed draws of openings and linked material clusters. The 95% simultaneous family covers the wallet and the four prespecified tasks, three permission contrasts and eleven probabilities in the main panel. Supplemental panels cover every type and six contrasts. Zero variation indicates no observed difference. Markers ring intervals that exclude zero. A crossing bracket needs two supported signs. The intervals do not include rerunning a model or changing the market generator. {details}""",
    )
    f.finish(fig, lang, alt, cap, o.replace, o.dpi)
