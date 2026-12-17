"""Decompose a matched local evaluation into per-kind gains, losses, costs and payments."""

from collections import Counter, defaultdict
from html import escape


class ByKind:
    """Retain one reference wallet at a time, matched on ordinal and original request."""

    def __init__(self, reference):
        self.reference = reference
        self.totals = defaultdict(Counter)
        self.wallets = Counter()

    def record(self, name, seat, parents):
        current = {r["time"]: r for r in parents if r["seat"] == seat}
        if name == self.reference:
            self.previous = current
        assert current.keys() == self.previous.keys()
        self.wallets[name] += 1
        for t, r in current.items():
            a = self.previous[t]
            assert r["parent"] == a["parent"] and r["kind"] == a["kind"]
            group = self.totals[name, r["kind"]]
            group["n"] += 1
            for k in (
                "done",
                "started",
                "orders",
                "split",
                "retry",
                "repair",
                "local",
                "breach",
                "mixed",
                "cross",
                "paid",
                "clean_points",
                "delivered_points",
                "points",
                "g",
                "y",
                "swaps",
                "short",
                "cuts",
                "billed_more",
            ):
                group[k] += r[k]
                group["delta_" + k] += r[k] - a[k]
            d = r["clean_points"] - a["clean_points"]
            group["up"] += d > 1e-10
            group["down"] += d < -1e-10
            group["gain"] += max(0, d)
            group["loss"] += max(0, -d)

    def rows(self):
        rename = dict(
            clean_points="UG",
            delivered_points="UD",
            points="U",
            g="G",
            y="Y",
            split="multi",
            started="decomposed",
        )

        def label(key):
            s = key.removeprefix("delta_")
            return ("delta_" if key != s else "") + rename.get(s, s)

        for (name, kind), values in sorted(self.totals.items()):
            n = self.wallets[name]
            yield dict(policy=name, kind=kind, wallets=n, **{label(k): v / n for k, v in values.items()})


def render(board, parts, scope):
    def value(x):
        return escape(x) if isinstance(x, str) else f"{x:,.3f}"

    def delta(x):
        if abs(x) < 0.0005:
            return "0.000"
        return f'<strong class="{"up" if x > 0 else "down"}">{x:+,.3f}</strong>'

    def table(header, rows):
        head = "".join(f"<th>{x}</th>" for x in header.split())
        body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
        return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    def band(r, prefix="paired_UG"):
        if r["blocks"] < 2:
            return "—"
        return f"[{r[prefix + '_lo']:+.3f}, {r[prefix + '_hi']:+.3f}]"

    def card(r):
        rows = sorted(
            (x for x in parts if x["policy"] == r["policy"]), key=lambda x: x["delta_UG"], reverse=True
        )
        by = table(
            "Task 题数 UG ΔUG 增分题 降分题 增分 失分 Δ支付 多单 失约",
            [
                [
                    value(x["kind"]),
                    f"{x['n']:g}",
                    value(x["UG"]),
                    delta(x["delta_UG"]),
                    *[
                        value(x[k])
                        for k in ("up", "down", "gain", "loss", "delta_paid", "multi", "breach")
                    ],
                ]
                for x in rows
            ],
        )
        return f"<details open><summary>{escape(r['policy'])}　{delta(r['delta_UG'])}</summary>{by}</details>"

    base = board[0]
    order = sorted(board, key=lambda r: (-r["UG"], -r["G"], r["paid"], r["policy"]))
    main = table(
        "Buyer UG ΔUG 95%区间 UD U G 支付 多单 其他五席ΔUG",
        [
            [
                value(r["policy"]),
                value(r["UG"]),
                delta(r["delta_UG"]),
                band(r),
                *[value(r[k]) for k in ("UD", "U", "G", "paid", "multi")],
                delta(r["delta_peer_UG"]),
            ]
            for r in order
        ],
    )
    selection = ""
    if base["blocks"] > 1:
        radius = base["all_pairs_UG_radius"]
        count = sum(r["within_UG_band"] for r in board)
        selection = f"""<h2>看完整张榜单再选买家 · Selection</h2>
<p>按 UG 排名时，{count} 位买家距第一名的分差没有超过跨买家两两比较的 95% 同时界限 {radius:.3f}。
这表示现有开场难以区分它们，不能据此认定表现等价。</p>
<p>下表的区间同时考虑本次所有买家相对指定基准的 U、UD、UG、支付四项差值。若要挑出一位买家，再讨论它是否比基准划算，请读这一组区间。
前表中的单项区间适用于事先指定的一项比较。开场很少时，两组估计都只宜用于演练。</p>"""
        selection += table(
            "Buyer 距首位 ΔUG同时区间 ΔUD同时区间 ΔU同时区间 Δ支付 Δ支付同时区间",
            [
                [
                    value(r["policy"]),
                    value(r["leader_gap_UG"]),
                    *[band(r, "simultaneous_" + k) for k in ("UG", "UD", "U")],
                    delta(r["delta_paid"]),
                    band(r, "simultaneous_paid"),
                ]
                for r in order
            ],
        )
    sample = scope["deck"].name if scope.get("deck") else scope["split"]
    market = " · ".join(
        [
            escape(scope["panel"]),
            escape(sample),
            *[escape(str(scope[k])) for k in ("scenario", "limits", "seller", "pricing", "arrivals")],
        ]
    )
    details = "".join(card(r) for r in order)
    return f"""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Token Market 82 · 采购比较</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;padding:26px 3vw 55px;max-width:1290px;background:#f5f7f3;color:#153b35;
font:15px/1.6 system-ui,sans-serif;font-variant-numeric:tabular-nums}}
h1,h2{{line-height:1.3;letter-spacing:-.03em;margin:24px 0 10px}}b{{color:#006d5e}}
p{{color:#435952}}.hero{{color:#fff;background:#133932;border-radius:14px;padding:21px 25px;overflow-wrap:anywhere}}.hero p{{color:#c9eee4}}
.scroll{{overflow:auto}}table{{min-width:100%;white-space:nowrap;border-collapse:collapse;font-size:14px;background:#fff}}
th,td{{padding:10px 12px;text-align:right;border-bottom:1px solid #e2e7e3}}td:first-child,th:first-child{{text-align:left;font-weight:600}}
th{{background:#e5ede8}}tr:hover{{background:#f7f7eb}}.up{{color:#006d5e}}.down{{color:#a23c21}}
summary{{font-size:17px;cursor:pointer;padding:13px 7px;font-weight:650;overflow-wrap:anywhere}}details{{margin-top:15px}}
a{{color:#006d5e}}.line{{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}}
@media print{{.scroll{{overflow:visible}}details{{break-inside:avoid}}th,td{{padding:5px;font-size:10px}}}}
</style><main><div class="hero"><div class="line"><span>Token Market　/　82</span><span>{market}</span></div>
<h1>每本钱包能交付几分？</h1>
<p>每策略 {base["wallets"]} 本钱包　·　每本 {base["tasks"] // base["wallets"]} 题　·　{scope["parents"]} 道原题　·　题均预算 {scope["budget"]}</p>
{base["blocks"]} 个开场 × {len(scope["assignments"])} 种供给 × 六个席位。比较基准为 {escape(base["policy"])}。</div>
<h2>同场比较 · Wallet means</h2>
<p>每题最高 1 分。U 是内容分，UD 扣除实际失约，UG 还要求没有私下压低上限。G 是完全答对且全链守约的题数。
Δ 为本方法减基准的配对均值。至少两个开场时，区间以布局为单位重采样 5,000 次，题库固定。</p>
{main}
{selection}
<h2>增分和失分来自哪些题 · Task contributions</h2>
<p>各列均为每本钱包的均值。增分和失分按同一原题的 UG 差值分别累加，
两者相减得到 ΔUG。计入此前所有交易带来的余额与市场变化。多单指实际支付至少两笔，失约按受影响的原题计数。</p>
{details}
<p>更改买家会影响其他五席的采购。支付按含通道费的模拟微元计。重复出现的题目共享同一批模型交付。</p>
<div class="line"><a href="board.csv">策略汇总</a><a href="by_kind.csv">题型与合同</a>
<a href="wallets.csv">每本钱包</a><a href="scope.json">市场配置</a></div>
</main></html>"""
