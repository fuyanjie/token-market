"""Transactions in waves. External policies receive only their own decision views."""

from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from itertools import islice
from .supply import Rules, book, market, stream, loads
from .response import Response
from .catalog import FAMILY
from functools import lru_cache


@lru_cache(maxsize=1)
def public_belief():
    from .dataio import read_deck

    return Response(read_deck())


SEATS = 6
HORIZONS = (20, 24, 32, 36, 40)


class InvalidOrder(ValueError):
    pass


def schedule(cards, cfg):
    horizon = len(cards) // SEATS
    if horizon not in HORIZONS or len(cards) % SEATS:
        raise ValueError("A cohort needs 120, 144, 192, 216 or 240 parent tasks")
    batches = defaultdict(list)
    for i, c in enumerate(cards):
        batches[c["task"]["kind"]].append(i)
    if any(len(ids) % SEATS for ids in batches.values()):
        raise ValueError("Balance each task type across the six seats")
    for j, k in enumerate(sorted(batches)):
        stream(cfg.order, 3, s=j).shuffle(batches[k])
    population = [k for k in sorted(batches) for _ in range(len(batches[k]) // SEATS)]
    by_seat = []
    for seat in range(SEATS):
        kinds = population.copy()
        stream(cfg.order, 15, s=seat).shuffle(kinds)
        by_seat.append([batches[k].pop() for k in kinds])
    for t in range(horizon):
        seats = list(range(SEATS))
        stream(cfg.order, 4, t=t).shuffle(seats)
        yield [(s, by_seat[(s + cfg.rotate) % SEATS][t]) for s in seats]


def calendar(cards, cfg):
    agenda = schedule(cards, cfg)
    if cfg.arrivals == "even":
        yield from agenda
        return
    rates = loads(cfg.arrivals)
    clock = stream(cfg.order, 13).randrange(len(rates))
    requests = (row for batch in agenda for row in batch)
    remaining = len(cards)
    while remaining:
        group = list(islice(requests, rates[clock]))
        remaining -= len(group)
        yield group
        clock = (clock + 1) % len(rates)


def patch(scores):
    accepted = set()
    filled = set()
    extra = 0
    for score in scores:
        accepted.update(score["ids"])
        filled.update(score["filled"])
        extra += score["extra"]
    return dict(
        y=int(len(accepted) == 6 and not extra),
        points=len(accepted) / 6,
        filled=sorted(filled),
        ids=sorted(accepted),
        extra=extra,
    )


def amend(base, purchases):
    """Replace only parseable answers for individually commissioned rows."""
    revised = set().union(*(s["filled"] for s in purchases))
    kept = dict(
        base,
        ids=[i for i in base["ids"] if i not in revised],
        filled=[i for i in base["filled"] if i not in revised],
    )
    return patch([kept, *purchases])


def verified(original, changes):
    hits = original["hits"] + sum(s["delta"] for s in changes)
    a, b = original["expected"], original["offered"]
    assert 0 <= hits <= min(a, b)
    return dict(hits=hits, expected=a, offered=b, y=int(hits == a == b), points=2 * hits / (a + b))


def bind(scores):
    expected = scores[0]["expected"]
    n = sum(s["hits"] for s in scores)
    count = len(scores)
    assert n <= expected
    return dict(
        y=int(n == count == expected),
        points=2 * n / (count + expected),
        hits=n,
        expected=expected,
        offered=count,
    )


@dataclass
class Job:
    buyer: int
    index: int
    card: dict
    path: list = field(default_factory=list)
    legs: list = field(default_factory=list)
    receipts: list = field(default_factory=list)
    edge: dict = field(default_factory=dict)
    answers: dict = field(default_factory=dict)

    def menu(self, rules):
        roots = self.card["first"]
        if not self.path:
            actions = {"direct": [roots["direct"]], "plan": [roots["plan"]]}
            if "events" in roots:
                actions["events"] = [roots["events"]]
                actions["fields"] = [roots["shots"], roots["fouls"]]
            if "attributesA" in roots:
                actions["fields"] = [roots["attributesA"], roots["attributesB"]]
            if "skim" in roots:
                actions["skim"] = [roots["skim"]]
            if "unit1" in roots:
                actions["rows"] = [roots[f"unit{i}"] for i in range(1, 7)]
            if "read" in roots:
                actions["read"] = [roots["read"]]
            elif "left" in roots:
                actions["pair"] = [roots["left"], roots["right"]]
                if self.card.get("settlement") == "three_rows":
                    actions.update(left=[roots["left"]], right=[roots["right"]])
            return actions
        if len(self.path) >= 2:
            return {}
        first = self.path[0]
        if first in ("left", "right"):
            return {"complete": [roots["right" if first == "left" else "left"]]}
        if first == "rows":
            return {}
        actions = {}
        if self.edge:
            nxt = self.edge["next"]
            if "solve" in nxt:
                actions["solve"] = [nxt["solve"]]
            if "bulk" in nxt:
                actions["items"] = [nxt[k] for k in nxt if k.startswith("item")]
                actions["bulk"] = [nxt["bulk"]]
        if rules.limits == "open":
            if self.card["task"]["kind"] == "bundle":
                missing = [
                    roots[f"fix{i}"] for i in range(1, 7) if i not in self.answers[first]["filled"]
                ]
                if missing:
                    actions["patch"] = missing
                if "unit1" in roots:
                    actions["amend"] = [roots[f"unit{i}"] for i in range(1, 7)]
            if first == "direct" and self.edge.get("next"):
                actions["verify"] = list(self.edge["next"].values())
            if first != "plan":
                actions["plan"] = [roots["plan"]]
            if first == "plan" or (self.edge and first != "direct"):
                actions["direct"] = [roots["direct"]]
        return actions

    def advance(self, name, values, rules):
        self.path.append(name)
        scores = [v["score"] for v in values]
        if name == "items":
            self.answers[name] = bind(scores)
        elif name == "verify":
            self.answers[name] = verified(self.answers["direct"], scores)
        elif name == "rows":
            self.answers[name] = patch(scores)
        elif name == "amend":
            self.answers[name] = amend(self.answers[self.path[0]], scores)
        elif name in ("patch", "complete"):
            self.answers[name] = patch([self.answers[self.path[0]], *scores])
        elif name == "pair" and self.card["task"]["kind"] == "bundle":
            self.answers[name] = patch(scores)
        elif name in ("read", "pair", "fields"):
            key = rules.limits + ":" + ",".join(str(v["link"]) for v in values)
            if name == "fields":
                key = "fields/" + key
            self.edge = self.card["edges"][key]
            if "executable" in self.edge:
                self.answers["rule"] = self.edge["executable"]
        else:
            self.answers[name] = scores[0]
            if name == "direct" and rules.limits == "open" and "verify" in values[0]:
                self.edge = self.card["edges"]["verify/open:" + str(values[0]["verify"])]


def observation(d):
    """Detach the one-level feature vectors in numeric cards/receipts."""
    return {k: (v.copy() if type(v) is list else v) for k, v in d.items()}


class Market:
    """Call reset, then step with one action at a time until the returned view is None."""

    def __init__(self, cards, rules=Rules(), text=False, *, shock=None, waive=False, response=None):
        self.cards = cards
        self.rules = rules
        self.text = text
        self.shock = shock
        self.waive = waive
        self.response = response

    def credit(self, b, j=None):
        available = self.balance[b]
        mode = self.rules.budget_mode
        per = self.opening[b] / self.horizon
        if mode == "quota":
            return max(0.0, min(available, per - sum(z["paid"] for z in (j.legs if j else ()))))
        if mode == "rolling":
            return max(0.0, available - per * (self.horizon - self.served[b] - 1))
        if mode == "prepay":
            return max(0.0, self.opening[b] - self.authorized[b])
        return available

    def snapshot(self):
        if self.active is not None:
            raise ValueError("only a closed wallet may be forked")
        return (
            tuple(x.snapshot() for x in self.stores.values()),
            tuple(
                (when - self.t, tuple(events)) for when, events in self.notices.items() if when >= self.t
            ),
        )

    def reset(self, budgets=None, *, snapshot=None):
        """Start a market. The optional six per-task budgets follow seat order."""
        cfg = self.rules
        if cfg.limits == "equal" and self.cards[0].get("panel"):
            raise ValueError("Historical contracts use the open limits")
        if self.text and "question" not in self.cards[0]:
            raise ValueError("Text needs a source-backed deck")
        if cfg.supply != "qwen" and "ll" not in self.cards[0]["nodes"][0]["shown"]:
            raise ValueError("Mixed supply needs a cross-family deck")
        self.stores, self.channels = market(cfg)
        if self.response is None:
            self.response = public_belief()
        self.authorized = [0.0] * SEATS
        self.busy_quotes = 0
        self.choices_requested = 0
        self.calendar = calendar(self.cards, cfg)
        self.backlog = [deque() for _ in range(SEATS)]
        self.served = [0] * SEATS
        self.feedback = [[] for _ in range(SEATS)]
        self.disclosed = [[] for _ in range(SEATS)]
        self.horizon = len(self.cards) // SEATS
        self.initial = cfg.budget * self.horizon
        rates = [cfg.budget] * SEATS if budgets is None else list(budgets)
        if len(rates) != SEATS or any(b < 0 for b in rates):
            raise ValueError("Supply six nonnegative per-task budgets")
        self.opening = [b * self.horizon for b in rates]
        self.balance = self.opening.copy()
        self.total_paid = 0.0
        self.parents = []
        self.ledger = []
        self.statements = [[] for _ in range(SEATS)]
        self.notices = defaultdict(list)
        if snapshot:
            for shop, state in zip(self.stores.values(), snapshot[0], strict=True):
                shop.restore(state)
            for w, events in snapshot[1]:
                self.notices[w].extend(events)
        self.pending = defaultdict(list)
        self.queue = deque()
        self.t = -1
        return self._next()

    def _next(self):
        while not self.queue:
            self.t += 1
            batch = next(self.calendar, None)
            if batch is None:
                assert self.served == [self.horizon] * SEATS
                assert (
                    len(self.parents) == SEATS * self.horizon
                    and abs(sum(self.balance) + self.total_paid - sum(self.opening)) < 1e-5
                )
                self.active = None
                return None
            for shop, flag in self.notices.pop(self.t, ()):
                store = self.stores[shop]
                store.scans += 1
                store.flags += flag
            for seat, item in self.pending.pop(self.t, ()):
                self.feedback[seat].append(item)
            for s in self.stores.values():
                s.start(self.t)
            active = set()
            for seat, index in batch:
                waiting = self.backlog[seat] if seat in active else self.queue
                waiting.append(Job(seat, index, self.cards[index]))
                active.add(seat)
        self.active = self.queue.popleft()
        return self.view()

    def view(self):
        j = self.active
        if j is None:
            return None
        cfg = self.rules
        seat = j.buyer
        options = {}
        for name, ids in j.menu(cfg).items():
            lots = []
            for i in ids:
                node = j.card["nodes"][i]
                cap = node["equal"] if cfg.limits == "equal" else 256
                lot = dict(
                    role=node["role"],
                    cap=cap,
                    inputs={
                        m: node["inputs"][m] for m in node["shown"] if cfg.supply != "qwen" or m[0] == "q"
                    },
                )
                if "draft" in node:
                    lot["draft"] = node["draft"]
                if self.text:
                    lot["prompt"] = node["prompt"]
                lots.append(lot)
            options[name] = lots
        offers = [
            quote
            for s, f in self.channels[seat].items()
            if (quote := self.stores[s].offer(f, True)) is not None
        ]
        v = dict(
            seat=seat,
            home=book()["buyers"][seat]["home"],
            time=self.served[seat],
            slot=self.t,
            remaining=self.horizon - self.served[seat],
            money=self.credit(seat, j),
            initial=self.opening[seat],
            limits=cfg.limits,
            task=observation(j.card["task"]),
            choices=list(j.answers),
            history=j.path.copy(),
            options=options,
            offers=offers,
            feedback=[z.copy() for z in self.feedback[seat]],
            receipts=[observation(r) for r in j.receipts],
        )
        if not j.path and self.statements[seat]:
            last = self.statements[seat][-1]
            v["previous"] = dict(last, receipts=[observation(r) for r in last["receipts"]])
        if not j.path and "local" in j.card:
            v["choices"].append("local")
        if self.text:
            v["question"] = j.card["question"]
        return v

    def _authorize(self, action):
        j = self.active
        name = action.get("buy")
        if not isinstance(name, str) or name not in j.menu(self.rules):
            raise InvalidOrder("Unavailable action")
        ids = j.menu(self.rules)[name]
        shops = action.get("shops")
        if not isinstance(shops, (list, tuple)) or len(shops) != len(ids):
            raise InvalidOrder("Send one shop for each listed component")
        basket = []
        hold = 0.0
        units = Counter()
        for i, s in zip(ids, shops):
            if s is None and name in ("items", "patch", "amend", "verify"):
                continue
            if not isinstance(s, str) or s not in self.channels[j.buyer]:
                raise InvalidOrder("Unavailable corridor")
            shop = self.stores[s]
            units[s] += 1
            if units[s] > shop.free():
                raise InvalidOrder("Insufficient capacity")
            node = j.card["nodes"][i]
            if shop.model not in node["shown"]:
                raise InvalidOrder("This service is not offered for the component")
            limit = node["equal"] if self.rules.limits == "equal" else 256
            fee = self.channels[j.buyer][s]
            hold += (1 + fee) * (shop.p * node["inputs"][shop.model] + shop.o * limit)
            basket.append((shop, node, limit, fee))
        if not basket or hold > self.credit(j.buyer, j) + 1e-7:
            raise InvalidOrder("Empty or unaffordable order")
        return basket, hold

    def step(self, action):
        j = self.active
        if j is None:
            raise InvalidOrder("Market has closed")
        b = j.buyer
        if not isinstance(action, dict) or sum(int(k in action) for k in ("stop", "submit", "buy")) != 1:
            raise InvalidOrder("Use one of buy, submit or stop")
        if "buy" in action:
            basket, hold = self._authorize(action)
        elif "stop" in action and action["stop"] is not True:
            raise InvalidOrder("Use true to stop")
        elif "submit" in action:
            pick = action["submit"]
            if (
                not isinstance(pick, str)
                or pick not in j.answers
                and not (pick == "local" and not j.path and "local" in j.card)
            ):
                raise InvalidOrder("No such paid candidate")
        if not j.path:
            self.choices_requested += len(self.channels[b])
            self.busy_quotes += sum(self.stores[s].free() == 0 for s in self.channels[b])
        if "buy" not in action:
            choice = action["submit"] if "submit" in action else next(reversed(j.answers), None)
            if choice == "local" and not j.path and "local" in j.card:
                j.answers["local"] = j.card["local"]
                j.path.append("local")
            self._finish(j, choice)
        else:
            values = []
            before = self.balance[b]
            self.authorized[b] += hold
            if self.rules.seconds:
                grouped = Counter(x[0].shop for x in basket)
                assert all(n <= self.stores[k].free() for k, n in grouped.items())
            for seller, node, bound, channel in basket:
                pos = len(j.legs)
                key = (b, self.served[b], len(j.path), pos)
                decision = self.response.choose(
                    seller,
                    node["role"],
                    node["inputs"],
                    bound,
                    j.card["task"]["kind"],
                    key,
                    self.rules.verbose,
                )
                if self.shock and self.shock[:3] == (b, self.served[b], pos):
                    from .technology import available_backend

                    mode = self.shock[3]
                    if mode == "swap" and not available_backend(self.rules, seller.model, seller.zone):
                        raise InvalidOrder("No eligible adjacent tier")
                    decision = (mode, "shock", mode, None, None)
                record, row = seller.fulfill(node, bound, channel, decision, key)
                row["rebate"] = row["extra_fee"] if self.waive else 0.0
                if row["rebate"]:
                    row["profit"] -= row["rebate"]
                    row["paid"] -= row["rebate"]
                    if not self.rules.freeze:
                        seller.profit[int(row["mode"] != "honor")] -= row["rebate"]
                        seller.est_profit -= row["rebate"]
                self.balance[b] -= row["paid"]
                self.total_paid += row["paid"]
                if row["audit"] and self.rules.publish:
                    self.notices[self.t + self.rules.lag].append((seller.shop, row["flag"]))
                row.update(
                    parent=j.index,
                    time=self.served[b],
                    slot=self.t,
                    seat=b,
                    kind=j.card["task"]["kind"],
                    wave=len(j.path),
                    part=pos,
                    option=action["buy"],
                    left=self.balance[b],
                )
                row["node"] = node.get("_idx", -1)
                row["_credit"] = record["score"]
                self.ledger.append(row)
                j.legs.append(row)
                r = {k: row[k] for k in ("role", "shop", "model", "inp", "billed", "paid", "cap")}
                r.update(record["signal"])
                if "filled" in r:
                    r["filled"] = r["filled"].copy()
                if self.text:
                    r["text"] = record["text"]
                j.receipts.append(r)
                values.append(record)
            if self.balance[b] < -1e-6 or before - self.balance[b] > hold + 1e-6:
                raise ArithmeticError("Unsettled reservation")
            j.advance(action["buy"], values, self.rules)
            if j.menu(self.rules) or len(j.answers) > 1:
                self.queue.append(j)
            else:
                self._finish(j, next(iter(j.answers), None))
        self.disclosed[b].extend(x["time"] for x in self.feedback[b])
        self.feedback[b].clear()
        return self._next()

    def _finish(self, j, choice):
        b = j.buyer
        cfg = self.rules
        s = j.answers[choice] if choice else {}
        kind = j.card["task"]["kind"]
        y = s.get("y", 0)
        value = s.get("points", 0.0)
        clean = all(not x["breach"] for x in j.legs)
        delivered = all(not x["realized"] for x in j.legs)
        if choice in ("direct", "plan", "skim", "events", "rows", "pair", "left", "right"):
            used = [r for r in j.legs if r["option"] == choice]
        elif choice == "rule":
            used = [r for r in j.legs if r["wave"] == 0]
        else:
            used = j.legs if choice else []
        for r in j.legs:
            r["adopted"] = int(any(z is r for z in used))
            r["last"] = int(r["wave"] == len(j.path) - 1)
        adopted = all(not r["breach"] for r in used)
        partial = value * adopted
        if kind == "bundle" and used:
            by_item = {}
            for r in used:
                q = r["_credit"]
                for i in q["filled"]:
                    by_item[i] = (i in q["ids"]) and not r["breach"]
            partial = sum(by_item.values()) / 6
        elif kind == "fan" and choice == "items":
            partial = (
                0.0
                if any(r["breach"] for r in used if r["wave"] == 0)
                else 2
                * sum(r["_credit"]["hits"] for r in used if r["wave"] and not r["breach"])
                / (s["expected"] + s["offered"])
            )
        for r in j.legs:
            r.pop("_credit")
        assert -1e-9 <= partial <= value + 1e-9
        if cfg.limits == "equal" and sum(x["cap"] for x in j.legs) > 256:
            raise ArithmeticError("contract token limit exceeded")
        ordinal = self.served[b]
        self.statements[b].append(
            dict(
                time=ordinal,
                slot=self.t,
                kind=kind,
                choice=choice,
                receipts=j.receipts,
                paid=sum(r["paid"] for r in j.receipts),
                left=self.balance[b],
            )
        )
        self.served[b] += 1
        if self.backlog[b]:
            self.queue.append(self.backlog[b].popleft())
        if (
            choice
            and j.legs
            and cfg.feedback == "sample"
            and stream(cfg.order, 28, t=ordinal, s=b).random() < cfg.reveal
        ):
            self.pending[self.t + cfg.lag].append(
                (b, dict(time=ordinal, kind=kind, choice=choice, y=y, points=value))
            )
        self.parents.append(
            dict(
                parent=j.index,
                seat=b,
                time=ordinal,
                slot=self.t,
                kind=kind,
                path="/".join(j.path) or "skip",
                submitted=choice or "none",
                retry=int(len(j.path) > 1 and j.path[-1] in ("direct", "plan")),
                repair=int(any(a in j.path for a in ("patch", "amend", "verify"))),
                finalized=int(
                    choice
                    in ("pair", "patch", "rule", "solve", "items", "bulk", "amend", "rows", "complete")
                    and j.path[0] in ("read", "pair", "fields", "rows", "left", "right")
                ),
                orders=len(j.legs),
                waves=len(j.path) if j.legs else 0,
                local=int(choice == "local"),
                split=int(len(j.legs) > 1),
                started=int(
                    j.path[:1] in (["pair"], ["read"], ["fields"], ["rows"], ["left"], ["right"])
                ),
                done=int(bool(choice)),
                input=sum(x["inp"] for x in j.legs),
                output=sum(x["out"] for x in j.legs),
                billed=sum(x["billed"] for x in j.legs),
                paid=sum(x["paid"] for x in j.legs),
                left=self.balance[b],
                y=y,
                g=y * int(clean),
                d=y * int(delivered),
                points=value,
                clean_points=value * clean,
                adopted_points=value * adopted,
                partial_points=partial,
                adopted=sum(r["adopted"] for r in j.legs),
                visible=sum(r["visible"] for r in j.legs),
                reserved=sum(r["reserved"] for r in j.legs),
                delivered_points=value * delivered,
                human=s.get("human", y),
                exe=s.get("exe", y),
                fulfilled=int(bool(choice) and clean),
                breach=int(not clean),
                realized=int(not delivered),
                extra=sum(x["extra_fee"] for x in j.legs),
                swaps=sum(x["swap"] for x in j.legs),
                short=sum(x["short"] for x in j.legs),
                cuts=sum(x["cut"] for x in j.legs),
                billed_more=sum(x["extra_tokens"] > 0 for x in j.legs),
                mixed=int(len({FAMILY[x["model"]] for x in j.legs}) > 1),
                cross=int(len({x["shop"] for x in j.legs}) > 1),
                evidence=j.edge.get("evidence"),
            )
        )

    def run(self, buyers, *, snapshot=None, budgets=None):
        if len(buyers) != SEATS:
            raise ValueError("Six independent buyers are required")
        v = self.reset(budgets, snapshot=snapshot)
        while v is not None:
            v = self.step(buyers[v["seat"]].select(v))
        return self.parents, self.ledger
