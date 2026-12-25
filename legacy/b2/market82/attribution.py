"""Attribute a buyer's wallet score to the decisions that changed it, using matched six-seat markets."""

from contextlib import nullcontext
from pathlib import Path
from .buyers import PEERS, STOP, buyer
from .engine import Market
from .client import External
from .planning import WEIGHTS


def score(run, start=0, field="clean_points"):
    return sum(r[field] for r in run[0][start:])


class Attribution:
    """Replay deterministic policies in the even-arrival market against the per-task single-order policy."""

    def __init__(
        self,
        deck,
        rules,
        seat=0,
        weights=WEIGHTS,
        *,
        control="adaptive_one",
        factory=None,
        response=None,
        dynamic_control=False,
    ):
        if rules.arrivals != "even":
            raise ValueError("Balance exchanges require one request per buyer per slot")
        if seat not in range(6):
            raise ValueError("Choose a seat between 0 and 5")
        self.seat = seat
        self.rules = rules
        self.deck = deck
        self.weights = weights
        self.response = response
        self.factory = factory or (lambda m: buyer(m, weights=self.weights))
        self.dynamic_control = dynamic_control
        if dynamic_control and control not in ("value_11", "invoice", "invoice_one"):
            raise ValueError("Need an observation-based billing filter")
        self.control = control
        self.single = self.rollout(control, -1)

    def rollout(self, method, cut, *, exchange=None, watch=False, inspect_run=False):
        seat = self.seat
        sim = Market(self.deck, self.rules, response=self.response)
        buyers = [buyer(m) if i != seat else None for i, m in enumerate(PEERS)]
        baseline = self.factory(self.control)
        actor = (
            External(method)
            if cut >= 0 and isinstance(method, Path)
            else nullcontext(self.factory(method) if cut >= 0 else None)
        )
        with actor as proposed:
            view = sim.reset()
            times = set()
            changed = -1
            transfer = 0.0
            while view is not None:
                if exchange and sim.t == exchange[0] + 1:
                    t, money = exchange
                    assert len(sim.parents) == 6 * (t + 1)
                    transfer = money - sim.balance[seat]
                    sim.balance[seat] = money
                    sim.total_paid -= transfer
                    view = sim.view()
                    exchange = None
                i = view["seat"]
                if i != seat:
                    action = buyers[i].select(view)
                elif view["time"] > cut:
                    action = baseline.select(view)
                elif self.dynamic_control:
                    # Both policies may place follow-up orders. The first differing action
                    # in a parent fixes the intervention. Later views in that parent can
                    # update the old buyer's filter, never its hypothetical purchases.
                    if changed != view["time"]:
                        shadow = baseline.select(view)
                    else:
                        (baseline.filter if self.control == "value_11" else baseline.beliefs).update(view)
                    action = proposed.select(view)
                    if changed != view["time"] and action != shadow:
                        changed = view["time"]
                        if watch:
                            times.add(changed)
                else:
                    # Feed stateful baselines prior purchased receipts, even when another
                    # policy was active. Only public first views are needed for the controls.
                    shadow = baseline.select(view) if not view["history"] else STOP
                    action = proposed.select(view)
                    if watch and (action != shadow if not view["history"] else "buy" in action):
                        times.add(view["time"])
                view = sim.step(action)
        own = [r for r in sim.parents if r["seat"] == seat]
        assert (
            exchange is None
            and abs(sum(r["paid"] for r in own) + sim.balance[seat] - sim.initial - transfer) < 1e-6
        )
        peers = [0.0] * sim.horizon
        for r in sim.parents:
            if r["seat"] != seat:
                peers[r["time"]] += r["clean_points"]
        if inspect_run:
            return own, peers, sorted(times), sim
        return own, peers, sorted(times)

    def compare(self, method):
        """Return the marginal events, public wallet totals and the two chronologies."""
        single = self.single
        h = len(self.deck) // 6
        final = self.rollout(method, h - 1, watch=True)
        times = final[-1]
        prior = single
        rows = []
        for i, t in enumerate(times):
            now = self.rollout(method, t) if i + 1 < len(times) else final
            left = prior[0][t]
            right = now[0][t]
            if prior[0][:t] != now[0][:t] or right != final[0][t]:
                raise ValueError(
                    "The buyer must repeat the same choices on a shared history. Fix its random seed."
                )
            assert left["parent"] == right["parent"] and left["time"] == t
            charge = right["paid"] - left["paid"]
            assert abs(charge + right["left"] - left["left"]) < 1e-6
            assert (
                0 <= right["left"] + 1.0e-6 <= self.rules.budget * h + 2.0e-6
                and 0 <= left["left"] + 1.0e-6 <= self.rules.budget * h + 2.0e-6
            )
            a = score(prior, t + 1)
            d = score(now, t + 1)
            calls = 0
            paid_diverge = wallet_diverge = first_cash_impact = -1
            if t == h - 1 or left["left"] == right["left"]:
                b, c = a, d
            else:
                last = times[i - 1] if i else -1
                old_new = self.rollout(method, last, exchange=(t, right["left"]))
                new_old = self.rollout(method, t, exchange=(t, left["left"]))
                assert old_new[0][: t + 1] == prior[0][: t + 1] and new_old[0][: t + 1] == now[0][: t + 1]
                b, c = score(old_new, t + 1), score(new_old, t + 1)
                calls = 2

                def diverge(a, b, score=False):
                    for idx in range(t + 1, h):
                        x, y = a[0][idx], b[0][idx]
                        if score:
                            if abs(x["clean_points"] - y["clean_points"]) > 1e-8:
                                return idx
                        elif x["path"] != y["path"] or abs(x["paid"] - y["paid"]) > 1.0e-7:
                            return idx
                    return -1

                paid_diverge = diverge(prior, old_new)
                wallet_diverge = diverge(prior, now)
                first_cash_impact = diverge(prior, old_new, True)
            # a, b, c, d cross the state induced by the new order with its after-payment balance.
            immediate = right["clean_points"] - left["clean_points"]
            later = d - a
            cash = 0.5 * ((b - a) + (d - c))
            market = 0.5 * ((c - a) + (d - b))
            assert abs(score(now) - score(prior) - immediate - later) < 1e-7
            assert abs(later - market - cash) < 1e-7
            if method in ("adaptive_retry", "retry_syntax"):
                assert right["split"] and charge > 0 and not right["started"]
            row = dict(
                time=t,
                parent=right["parent"],
                first_payment_change=paid_diverge,
                first_outcome_change=first_cash_impact,
                first_path_change=wallet_diverge,
                cash_exchange=int(calls > 0),
                needs_extra_credit=int(abs(charge) > 1.0e-7 and calls > 0),
                delta_u=right["points"] - left["points"],
                delta_ud=right["delivered_points"] - left["delivered_points"],
                delta_ua=right["adopted_points"] - left["adopted_points"],
                old_paid=left["paid"],
                new_paid=right["paid"],
                current_breach=right["breach"] - left["breach"],
                old_orders=left["orders"],
                new_orders=right["orders"],
                reference=left["path"],
                decision=right["path"],
                old_submission=left["submitted"],
                new_submission=right["submitted"],
                old_UG=left["clean_points"],
                new_UG=right["clean_points"],
                old_balance=left["left"],
                new_balance=right["left"],
                w00=a,
                w01=b,
                w10=c,
                w11=d,
                kind=right["kind"],
                mode="split"
                if right["started"]
                else "replace"
                if right["retry"]
                else "patch"
                if right["repair"]
                else "change",
                events=1,
                calls=calls + 1,
                UG=immediate + later,
                current=immediate,
                future=later,
                cash=cash,
                residual=immediate + cash + market - (score(now) - score(prior)),
                market=market,
                interaction=d - b - c + a,
                cash_old=b - a,
                cash_new=d - c,
                market_old=c - a,
                market_new=d - b,
                spent=score(now, 0, "paid") - score(prior, 0, "paid"),
                current_cost=charge,
                later_cost=score(now, t + 1, "paid") - score(prior, t + 1, "paid"),
                U=score(now, 0, "points") - score(prior, 0, "points"),
                G=score(now, 0, "g") - score(prior, 0, "g"),
                peer_UG=sum(now[1]) - sum(prior[1]),
                peer_current=now[1][t] - prior[1][t],
                additional_legs=right["orders"] - left["orders"],
                win_now=int(immediate > 1e-8),
                lose_now=int(immediate < -1e-8),
                lost_later=int(later < -1e-8),
                reversal=int(immediate > 1e-8 and immediate + later < -1e-8),
                rescued=int(immediate < -1e-8 and immediate + later > 1e-8),
                lost_by_cash=int(cash < -1e-8),
                affected_market=int(abs(market) > 1e-8),
            )
            if self.dynamic_control:
                for label, rec in [("before", left), ("after", right)]:
                    for item in (
                        "started",
                        "done",
                        "finalized",
                        "breach",
                        "repair",
                        "retry",
                        "split",
                        "local",
                        "output",
                        "input",
                    ):
                        row[label + "_" + item] = rec[item]
            rows.append(row)
            prior = now
        if not rows and single[0] != final[0]:
            raise ValueError("No decision change can account for the different final wallet.")
        for key, field in [("UG", "clean_points"), ("U", "points"), ("G", "g"), ("spent", "paid")]:
            assert (
                abs(sum(r[key] for r in rows) - score(final, 0, field) + score(single, 0, field)) < 1e-6
            )
        assert abs(sum(r["peer_UG"] for r in rows) - sum(final[1]) + sum(single[1])) < 1e-7
        totals = {
            k: sum(r[k] for r in rows)
            for k in ("UG", "current", "future", "cash", "market", "peer_UG", "spent", "reversal")
        }
        totals.update(
            orders_changed=len(rows),
            tasks=h,
            base=score(single),
            score=score(final),
            reference_paid=score(single, 0, "paid"),
            paid=score(final, 0, "paid"),
            runs=1 + (sum(r["calls"] for r in rows) or 1),
        )
        ledger = []
        for x, y in zip(single[0], final[0]):
            ledger.append(
                dict(
                    time=x["time"],
                    kind=x["kind"],
                    reference=x["path"],
                    decision=y["path"],
                    old_submission=x["submitted"],
                    new_submission=y["submitted"],
                    parent=x["parent"],
                    old_UG=x["clean_points"],
                    new_UG=y["clean_points"],
                    old_paid=x["paid"],
                    new_paid=y["paid"],
                    old_balance=x["left"],
                    new_balance=y["left"],
                )
            )
        return rows, totals, ledger


LABELS = {
    "wiki": "电影比较",
    "mu": "多跳问答",
    "fin": "财务计算",
    "tat": "财报单问",
    "bundle": "财报六问",
    "fan": "清单核验",
    "sql": "多行查询",
    "live": "比赛统计",
    "paper": "论文证据",
    "tanq": "跨来源制表",
}
PATHS = {
    "skip": "跳过",
    "direct": "直答",
    "plan": "计划式整单",
    "pair": "并行分工",
    "read": "笔记",
    "fields": "分属性",
    "solve": "汇总",
    "rows": "六笔委托",
    "bulk": "批量查询",
    "items": "逐项查询",
    "local": "本地计算",
    "patch": "补行",
    "amend": "逐行复核",
    "verify": "逐键复核",
    "skim": "检索作答",
    "events": "事件核查",
    "left": "前半",
    "right": "后半",
    "complete": "补另一半",
}


def render(rows, totals, ledger, setup):
    from html import escape

    def path(x):
        return " → ".join(PATHS.get(k, k) for k in x.split("/"))

    def change(x):
        if abs(x) < 0.0005:
            return "0.000"
        return f'<b class="{"up" if x > 0 else "down"}">{x:+.3f}</b>'

    def info(k, v):
        return f"<div><small>{k}</small><strong>{v}</strong></div>"

    def receipt(r):
        lead = "当题提高，整本下降" if r["reversal"] else "当题下降，整本提高" if r["rescued"] else ""
        highlight = f"<mark>{lead}</mark>" if lead else ""
        return f"""<details {"open" if r["time"] == featured else ""}>
        <summary><span class="number">{r["time"] + 1:02}</span><span><b>{LABELS[r["kind"]]}</b>
        <small>{path(r["reference"])}　→　{path(r["decision"])}</small>{highlight}</span>
        <span class="net"><small>整本变化</small>{change(r["UG"])}</span></summary>
        <div class="body">
        <div class="stats">{info("当题分差", change(r["current"]))}{info("后续现金", change(r["cash"]))}
        {info("后续市场", change(r["market"]))}{info("其他五席合计", change(r["peer_UG"]))}</div>
        <p>该题实付变化 {r["current_cost"]:+,.2f}，余下付款变化 {r["later_cost"]:+,.2f}。本题合格分从 {r["old_UG"]:.3f} 变成 {r["new_UG"]:.3f}。</p>
        <div class="scroll"><table><thead><tr><th>余下任务合格分</th><th>原余额 {r["old_balance"]:,.2f}</th>
        <th>新余额 {r["new_balance"]:,.2f}</th></tr></thead><tbody>
        <tr><th>原订单后的市场</th><td><strong>{r["w00"]:.3f}</strong></td><td>{r["w01"]:.3f}</td></tr>
        <tr><th>新订单后的市场</th><td>{r["w10"]:.3f}</td><td><strong>{r["w11"]:.3f}</strong></td></tr>
        </tbody></table></div>
        <p class="hint">粗体为实际剩余金额下的后续分数。另两格将余额互换，再让六席重新采购。每行用右列减去左列，取两行平均，得到现金项。对每列用下行减去上行，再求平均，得到市场项。</p></div></details>"""

    def record(r):
        return f"""<tr><td>{r["time"] + 1}</td><td>{LABELS[r["kind"]]}</td>
        <td>{path(r["reference"])}</td><td>{path(r["decision"])}</td>
        <td>{r["old_balance"]:,.2f}</td><td>{r["new_balance"]:,.2f}</td><td>{change(r["new_UG"] - r["old_UG"])}</td></tr>"""

    featured = (
        max(rows, key=lambda r: (r["reversal"], abs(r["UG"]), abs(r["cash"])))["time"] if rows else -1
    )
    label = escape(setup["method"])
    groups = {"joint": "三类并存", "honest": "全部履约"}
    world = groups.get(setup["scenario"], setup["scenario"])
    cards = "".join(map(receipt, rows)) or "<p>同一市场中两种买家的决定完全一致。</p>"
    top = (
        info("当题合计", change(totals["current"]))
        + info("后续现金", change(totals["cash"]))
        + info("后续市场", change(totals["market"]))
        + info("整本合格分差", change(totals["UG"]))
    )
    css = """*{box-sizing:border-box}body{margin:0;background:#f6f7f3;color:#142f2d;font:15px/1.64 -apple-system,BlinkMacSystemFont,Arial,"PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
    main{max-width:940px;margin:auto;padding:36px 20px 90px}header{font-weight:650;color:#046858;font-size:14px;letter-spacing:.04em;border-bottom:1px solid #cfdcd5;padding-bottom:16px}
    h1,h2{line-height:1.32;letter-spacing:-.025em}h1{font-size:clamp(26px,4vw,38px);margin:22px 0 12px}h2{font-size:21px;margin:34px 0 9px}
    small,.hint{color:#536861;font-size:13px}small{display:block;margin:2px 0}
    p{margin:12px 0}.up{color:#007362}.down{color:#ae411e}
    .stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-radius:9px;background:#e9f2ed;margin:12px 0}
    .stats div{padding:12px 18px}.stats strong,.net{font-size:21px;line-height:1.4;font-weight:620}
    .headline{background:#123b35;color:white}.headline small{color:#cbe3d9}.headline .up{color:#84e4c7}.headline .down{color:#ffb294}
    details{background:white;border:1px solid #d2dfd7;border-radius:10px;margin:10px 0}
    summary{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:15px;align-items:center;cursor:pointer;padding:15px 20px;list-style:none}
    summary::-webkit-details-marker{display:none}.net{text-align:right}.number{color:#0e6458;font-weight:650}.number:before{content:"＋";padding-right:10px}details[open] .number:before{content:"−"}
    .body{padding:0 20px 12px}.scroll{overflow:auto;border-radius:8px;background:white}table{width:100%;border-collapse:collapse}
    th,td{border-bottom:1px solid #e1e8e3;padding:9px 13px;text-align:right;white-space:nowrap;font-size:14px}th{background:#edf2ef}td:first-child,th:first-child{text-align:left}
    mark{background:#fbeddf;color:#8f391a;font-size:12px;padding:3px 6px;border-radius:4px}
    code{overflow-wrap:anywhere;color:#174f47}a{color:#006658}footer{color:#4f695f;font-size:13px;margin-top:25px}
    @media(max-width:620px){.stats{grid-template-columns:1fr 1fr}main{padding:20px 12px 48px}.stats div{padding:8px 13px}summary{padding:12px;gap:9px}.number:before{padding-right:3px}.body{padding:0 10px 10px}.net{font-size:17px}}"""
    return f"""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Token Market · 逐笔归因</title><style>{css}</style><main><header>Token Market　 /　 逐笔归因　 ·　 {setup["panel"]}　 /　 {setup["split"]}</header>
    <h1>一笔决定，改变了后面多少工作？</h1>
    <p>第 {setup["seat"]} 席　·　{totals["tasks"]} 题　·　题均预算 {setup["budget"]} 微元　·　{world}　·　{setup["supply"]}</p>
    <div class="stats headline">{top}</div>
    <p>单笔买家 <code>adaptive_one</code> 得 {totals["base"]:.3f} 分，支付 {totals["reference_paid"]:,.2f}。
    换成 <code>{label}</code> 得 {totals["score"]:.3f} 分，支付 {totals["paid"]:,.2f}。原题最高一分，所有相关交易都须按约交付。</p>
    <h2>{len(rows)} 个决策改变了购买路径</h2>
    <p class="hint">逐题让新买家多接手一道委托，余下交回单笔买家。每个位置与上一次部署比较，前面的成交完全相同。展开一行查看更换余额后的两次交易。其他五席单列。</p>
    {cards}
    <h2>两位买家各自从头做到底</h2>
    <p class="hint">这里比较整本交易的同一道题。前面的支付和抽检会影响后面的选择，所以逐题分差和上面的逐笔贡献可以不同。两者各自加总等于同一个整本分差。</p>
    <div class="scroll"><table><thead><tr><th>题序</th><th>委托</th><th>原路径</th><th>新路径</th><th>原余额</th><th>新余额</th><th>当题分差</th></tr></thead><tbody>
    {"".join(map(record, ledger))}</tbody></table></div>
    <footer>同一开场共执行 {totals["runs"]} 本焦点钱包。单个开场用于解释行为。<br>
    <a href="effects.csv">逐笔分解</a>　·　<a href="ledger.csv">两条账本</a>　·　<a href="wallet.json">运行参数与总分</a></footer></main></html>"""


def main():
    from argparse import ArgumentParser
    import json, csv
    from .evaluate import layouts
    from .supply import Rules, TREATMENTS
    from .dataio import panel, PANELS

    p = ArgumentParser(description=__doc__)
    p.add_argument("method", help="Built-in name, buyer.py, or an entrant directory")
    p.add_argument("--panel", choices=[x for x in PANELS if x not in ("raw", "given")], default="main")
    p.add_argument("--split", choices=("train", "develop"), default="develop")
    p.add_argument("--seat", type=int, choices=range(6), default=0)
    p.add_argument("--seed", type=int, default=732)
    p.add_argument("--budget", type=int, default=200)
    p.add_argument("--scenario", choices=tuple(TREATMENTS), default="joint")
    p.add_argument("--limits", choices=("open", "equal"), default="open")
    p.add_argument("--supply", choices=("mixed", "qwen"), default="mixed")
    p.add_argument("--output", type=Path, required=True)
    opt = p.parse_args()
    config = layouts(
        Rules(budget=opt.budget, scenario=opt.scenario, supply=opt.supply, limits=opt.limits), opt.seed, 1
    )[0]
    inputs = panel(opt.panel, split=opt.split)
    candidate = Path(opt.method)
    player = candidate if candidate.exists() else opt.method
    events, totals, ledger = Attribution(inputs, config, opt.seat).compare(player)
    setup = dict(
        vars(opt),
        method=candidate.name if isinstance(player, Path) else player,
        layout=config.layout,
        order=config.order,
    )
    setup.pop("output")
    opt.output.mkdir(parents=True, exist_ok=True)
    for name, rows in [("effects", events), ("ledger", ledger)]:
        with (opt.output / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(
                f,
                fieldnames=list(rows[0]) if rows else ["time", "kind", "UG", "current", "cash", "market"],
            )
            w.writeheader()
            w.writerows(rows)
    (opt.output / "wallet.json").write_text(
        json.dumps(dict(setup=setup, totals=totals), indent=2) + "\n", encoding="utf-8"
    )
    (opt.output / "report.html").write_text(render(events, totals, ledger, setup), encoding="utf-8")
    print(json.dumps(totals, indent=2))
    print(opt.output / "report.html")


if __name__ == "__main__":
    main()
