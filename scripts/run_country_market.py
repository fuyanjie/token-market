"""Compare destination admission, service terms and fallback authorization on paired market orders."""
import argparse
import csv
import gzip
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tokenmarket.config import load_config
from tokenmarket.contracts import Contracts
from tokenmarket.country_market import CountryContracts
from tokenmarket.roster import materialize
from tokenmarket.sellers import Reputation
from tokenmarket.sim import build_backends, prepare, run_single


class FixedLottery:
    """Same ordering of affordable posted offers in every arm, independent of outcomes."""
    def __init__(self, seed):
        self.seed = seed
        self.step = -1
        self.de_candidates = 0

    def deliver(self, labels):
        self.step += 1
        self.de_candidates = 0

    def choose(self, buyer, candidates, listed, cost, task_type):
        self.de_candidates = sum(s.jurisdiction == "DE" for s in candidates)
        affordable = [s for s in candidates if cost(s) <= buyer.remaining]
        return min(affordable, default=None,
                   key=lambda s: random.Random(f"country-choice-{self.seed}-{self.step}-{s.id}").random())


ARMS = ("base82", "listing", "terms", "path", "both", "both_without_de_admission")


def replay(raw, seed, arm, pool, backends):
    cfg = materialize(raw)
    if arm == "base82":
        book = Contracts(cfg, seed, "checkout", "receipt")
    else:
        settings = cfg["country_market"]
        settings.update(buy_required_terms=arm in ("terms", "both", "both_without_de_admission"),
                        authorize_fallback=arm in ("path", "both", "both_without_de_admission"))
        if arm == "both_without_de_admission":
            cfg["compliance"]["adequacy"]["BR"].remove("DE")
        book = CountryContracts(cfg, seed)
    cfg["seller_contract_book"] = book
    cfg["market"].update(quality_disclosure="rate_count", paired_disclosure_schedule=True, t5_fixed_audit=True)
    cfg["market"]["feedback"].update(mode="delayed_sparse", rule="uniform", reveal_prob=.2, delay_L=4)
    policy = FixedLottery(seed)
    orders = []

    class Log:
        def write(self, row):
            i = len(orders)
            filled = row["status"] == "allowed"
            correct = filled and bool(row["correct"])
            sid = row["seller_id"]
            loc = book.paths.get((i, sid), {}) if isinstance(book, CountryContracts) else {}
            old = book.audit.get(i, {})
            violation = bool(old.get("contract_breach") or old.get("extra") or row["violation"]
                             or loc.get("location_breach") or loc.get("terms_breach"))
            qualified = correct and row["attack_mode"] == "none" and not violation
            row_region = row["seller_jurisdiction"]
            actual = old.get("actual_region", "") if filled else ""
            if row_region in ("KR", "CA"):
                actual = loc.get("executed_country", "")
            orders.append(dict(arm=arm, seed=seed, step=i, buyer=row["buyer_id"], task=row["task_id"],
                               origin=row["buyer_jurisdiction"], sensitivity=row["sensitivity"],
                               seller=sid, country=row_region, executed_country=actual,
                               executed_province=loc.get("executed_province",""),
                               de_candidates=policy.de_candidates, filled=int(filled), correct=int(correct),
                               qualified=int(qualified), paid=row["actual_cost"]+row["audit_cost"],
                               restricted=int(loc.get("restricted",False)), fallback=int(loc.get("fallback",False)),
                               stopped=int(loc.get("stopped",False)), processing_only=int(loc.get("processing_only",False)),
                               location_breach=int(loc.get("location_breach",False)), terms_breach=int(loc.get("terms_breach",False)),
                               correct_country_breach=int(correct and (loc.get("location_breach") or loc.get("terms_breach") or False))))
    run_single(cfg, "posted_price", "t5_recommender_compliant", seed, backends, Reputation(cfg["models"]),
               Log(), pool, disclosure_policy=policy)
    return orders


def summarize_destinations(folder):
    totals = defaultdict(Counter)
    measures = ("filled", "correct", "qualified", "terms_breach", "location_breach", "stopped",
                "correct_country_breach", "processing_only")
    with gzip.open(folder / "orders.csv.gz", "rt", newline="") as f:
        for row in csv.DictReader(f):
            if row["country"]:
                totals[row["arm"], row["country"]].update({k: int(row[k]) for k in measures})
    with (folder / "destinations.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["arm", "country", *measures])
        writer.writeheader()
        for (arm, country), counts in sorted(totals.items()):
            writer.writerow(dict(arm=arm, country=country, **counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", nargs="+", type=int, default=list(range(520,540)))
    parser.add_argument("--out", type=Path, default=ROOT/"results/country_market94")
    args = parser.parse_args()
    folder = ROOT/"configs/seller_contracts"
    original = load_config(str(folder/"market82.yaml"))
    expanded = load_config(str(folder/"market94_legacy.yaml"))
    roster = materialize(expanded)
    assert roster["sellers"][:82] == materialize(original)["sellers"]
    assert len(set(s["id"] for s in roster["sellers"])) == len(roster["sellers"]) == 94
    pool, cache, _, _ = prepare(roster, cache_path=str(ROOT/roster["run"]["cache_file"]), log=lambda *_:None)
    backends = build_backends(roster, {"mock","local_hf"}, cache)
    args.out.mkdir(parents=True, exist_ok=True)
    totals = {arm: Counter() for arm in ARMS}
    with gzip.open(args.out/"orders.csv.gz", "wt", newline="") as f:
        writer = None
        for seed in args.seeds:
            reference = None
            for arm in ARMS:
                rows = replay(original if arm == "base82" else expanded, seed, arm, pool, backends)
                keys = [(r["buyer"],r["task"],r["sensitivity"]) for r in rows]
                if reference is None:
                    reference = keys
                assert keys == reference and len(keys) == 480
                if writer is None:
                    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                for r in rows:
                    totals[arm].update(requests=1, **{k:r[k] for k in (
                        "filled","correct","qualified","paid","terms_breach","location_breach","stopped","correct_country_breach")})
    with (args.out/"summary.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["arm",*totals[ARMS[0]]])
        writer.writeheader()
        for arm, numbers in totals.items():
            writer.writerow(dict(arm=arm,**numbers))
    summarize_destinations(args.out)


if __name__ == "__main__":
    main()
