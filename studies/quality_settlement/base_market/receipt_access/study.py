"""Receipt access with common random checks in the 40-seller procurement market."""
import csv
import gzip
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verify_who"))
import experiment as market
from tokenmarket.disclosure import QualityDisclosure

ARMS = ("settlement", "private", "public")


class ReceiptViews(market.Evidence):
    def __init__(self, access):
        super().__init__()
        self.access = access
        self.personal = defaultdict(lambda: QualityDisclosure("tier"))
        self.last_decision = None

    def deliver(self, labels):
        for label in labels:
            if self.access != "settlement":
                self.personal[label.buyer.id]._record(label)
            if self.access == "public":
                self._record(label)

    def evaluate(self, mode, buyer, options, task_type=None):
        self.current_listing = {sid: listed for sid, listed, cost in options}
        own = self.personal[buyer.id]
        own_choice, own_scores = own.rank_options("tier", buyer, options, task_type)
        if self.access == "public":
            chosen, scores = self.rank_options("tier", buyer, options, task_type)
            other = self.count[chosen] - own.count[chosen]
        else:
            # In the settlement arm the buyer's history stays empty. The
            # standard tier policy falls back to listings for unrated sellers.
            chosen, scores, other = own_choice, own_scores, 0
        self.last_score = scores[chosen]
        self.last_decision = (buyer.id, chosen, own.count[chosen], other, own_choice)
        return chosen


class AccessBook(market.VerificationBook):
    def __init__(self, seed, access):
        super().__init__(seed, "random")
        self.history = ReceiptViews(access)
        self.decisions = {}

    def trade(self, i, buyer, t, correct, revealed, actual, rec):
        owner, chosen, own, other, private_choice = self.history.last_decision
        assert owner == buyer.id and chosen == rec["seller_id"]
        self.decisions[i] = dict(own_labels=own, other_labels=other,
                                 private_choice=private_choice, changed=int(chosen != private_choice))
        super().trade(i, buyer, t, correct, revealed, actual, rec)


def record_metrics(r):
    cross = r["filled"] and r["cross"]
    return dict(requests=1, filled=r["filled"], clean=r["clean"], proof=r["proof"],
                selected=r["selected"], fees=r["verify"], paid=r["purchase"]+r["audit"]+r["verify"],
                cross_fill=int(cross), cross_clean=r["clean"]*cross, cross_proof=r["proof"]*cross,
                cross_selected=r["selected"]*cross, cross_returned=r["returned"]*cross,
                external=int(r["other_labels"]>0), changed=r["changed"],
                cross_changed=r["changed"]*cross)


def validate_history(rows, arm):
    events = defaultdict(list)
    observed = Counter()
    for r in rows:
        for buyer, seller in events.pop(r["step"], []):
            observed[buyer, seller] += 1
            observed[seller] += 1
        if r["filled"]:
            own = observed[r["buyer"], r["seller"]]
            assert r["own_labels"] == (0 if arm == "settlement" else own)
            assert r["other_labels"] == (observed[r["seller"]]-own if arm == "public" else 0)
        if r["receipt"] is not None:
            events[max(r["receipt"], r["close"]+1)].append((r["buyer"],r["seller"]))


def main():
    ref = {}
    with gzip.open(market.OUT / "orders.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            if row["policy"] == "random":
                ref[int(row["seed"]),int(row["step"])] = row
    totals = defaultdict(Counter)
    buyers = defaultdict(Counter)
    corridors = defaultdict(Counter)
    market_rows = []
    paired = []
    with gzip.open(HERE / "orders.csv.gz", "wt") as f:
        writer = None
        for seed in market.base.TEST:
            config = market.base.cfg_for(seed)
            home = {b["id"]:b["jurisdiction"] for b in config["buyers"]}
            seller_country = {s["id"]:s["jurisdiction"] for s in config["sellers"]}
            runs = {}
            slots = {}
            for arm in ARMS:
                book = AccessBook(seed, arm)
                rows, counts = market.run_market(seed, "random", book)
                runs[arm] = rows
                local = Counter()
                batch_positions = defaultdict(list)
                filled_rank = 0
                for r in rows:
                    historical = ref[seed,r["step"]]
                    assert (r["buyer"], r["task"], r["kind"]) == tuple(historical[k] for k in ("buyer","task","kind"))
                    if arm == "public":
                        assert all(historical[k] == ("" if v is None else str(v)) for k,v in r.items())
                    r["policy"] = arm
                    if r["filled"]:
                        if r["selected"]:
                            batch_positions[r["batch"]].append(filled_rank % 10)
                        filled_rank += 1
                        meta = book.decisions[r["step"]]
                    else:
                        meta = dict(own_labels=0, other_labels=0, private_choice="", changed=0)
                    r.update(meta)
                    r.update(payer=r["buyer"] if r["selected"] else "", buyer_country=home[r["buyer"]],
                             seller_country=seller_country[r["seller"]] if r["filled"] else "")
                    measures = record_metrics(r)
                    local.update(measures)
                    totals[arm].update(measures)
                    buyers[arm,r["buyer"]].update(measures)
                    if r["filled"]:
                        corridors[arm,r["buyer_country"],r["seller_country"]].update(measures)
                    if writer is None:
                        writer = csv.DictWriter(f, r)
                        writer.writeheader()
                    writer.writerow(r)
                for batch, positions in batch_positions.items():
                    assert slots.setdefault(batch, positions) == positions
                validate_history(rows, arm)
                assert abs(local["fees"]-market.FEE*local["selected"]) < 1e-8
                assert abs(local["paid"]-counts["paid"]) < 1e-8
                market_rows.append(dict(seed=seed, arm=arm, **local))
            for left,right in (("settlement","private"),("settlement","public"),("private","public")):
                common = gained = lost = 0
                for x,y in zip(runs[left],runs[right]):
                    a,b = bool(x["filled"] and x["cross"]),bool(y["filled"] and y["cross"])
                    if a and b:
                        common += y["clean"]-x["clean"]
                    elif b:
                        gained += y["clean"]
                    elif a:
                        lost += x["clean"]
                paired.append(dict(seed=seed, left=left, right=right, both_cross=common,
                                   only_right_cross=gained, only_left_cross=lost, cross_delta=common+gained-lost))
    market.write_csv("summary.csv",[dict(arm=a,**g) for a,g in totals.items()],HERE)
    market.write_csv("markets.csv",market_rows,HERE)
    market.write_csv("buyers.csv",[dict(arm=a,buyer=b,**g) for (a,b),g in sorted(buyers.items())],HERE)
    market.write_csv("corridors.csv",[dict(arm=a,origin=o,destination=d,**g) for (a,o,d),g in sorted(corridors.items())],HERE)
    market.write_csv("cross_pairs.csv",paired,HERE)
    rng = np.random.default_rng(3001)
    idx = rng.integers(0,len(market.base.TEST),(10000,len(market.base.TEST)))
    contrasts = []
    for left,right in (("settlement","private"),("settlement","public"),("private","public")):
        for key in ("clean","cross_clean"):
            d = np.array([r[key] for r in market_rows if r["arm"]==right]) - np.array(
                [r[key] for r in market_rows if r["arm"]==left])
            lo,hi = np.percentile(d[idx].mean(axis=1)/4.8,[2.5,97.5])
            contrasts.append(dict(left=left,right=right,metric=key,total=sum(d),per100=d.mean()/4.8,
                                  low_per100=lo,high_per100=hi))
    market.write_csv("effects.csv",contrasts,HERE)


if __name__ == "__main__":
    main()
