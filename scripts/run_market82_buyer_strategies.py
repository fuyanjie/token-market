"""Compare purchase objectives and receipt funding on the fixed 82-shop contract market."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
import sys

from run_buyer_receipts import FEE, Market
from tokenmarket.country_market import CountryContracts
from run_seller_contracts import Contracts, Reputation, build_backends, load_config, materialize, prepare, run_single

ROOT = Path(__file__).resolve().parents[1]


def evaluate(cfg, pool, backends, seed, rule, multiplier, purpose_settings, detailed=False, order_sink=None,
             *, audit_inbox=None):
    country = bool(cfg.get("country_market"))
    book = CountryContracts(cfg, seed) if country else Contracts(cfg, seed, "checkout", "receipt")
    market = dict(cfg["market"], quality_disclosure="rate_count", paired_disclosure_schedule=True,
                  t5_fixed_audit=True)
    market["budget_multiplier"] *= multiplier
    purpose = rule in ("mandatory", "optional", "loss", "acceptance")
    market["feedback"] = dict(market["feedback"], mode="delayed_sparse", rule="uniform",
                              delay_L=1, reveal_prob=.2 if purpose else 0.)
    setting = dict(cfg, market=market, seller_contract_book=book)
    receipts = None
    if purpose:
        setting["buyer_purpose"] = dict(purpose_settings, mode=rule)
    else:
        receipts = Market(seed, rule, risk_receipts_by_type=market.get("risk_receipts_by_type", False),
                          audit_inbox=audit_inbox)
        receipts.priors = {}

    totals = Counter()
    requests = []

    class Log:
        def write(self, row):
            index = len(requests)
            requests.append((row["task_id"], row["buyer_id"]))
            if receipts is not None:
                if rule == "risk" and row["status"] == "allowed":
                    offers = receipts.context[row["buyer_id"]][1]
                    receipts.priors[index] = next(p for sid,p,_ in offers if sid == row["seller_id"])
                receipts.record(row)
                if audit_inbox is not None and row["audited"]:
                    audit_inbox.send(index, row["buyer_id"], row["seller_id"], row["cross_border"],
                                     row["swap_detected"], row["theft_detected"],
                                     difficulty=row["difficulty"] if market.get("hard_switch_risk") else None)
            if row["status"] != "allowed":
                if order_sink:
                    order_sink(index, row, False)
                return
            if row["seller_jurisdiction"] in ("DE","KR","NZ","CA"):
                totals["new_destination_orders"] += 1
            receipt = book.audit[index]
            correct = bool(row["correct"])
            attack = row["attack_mode"] != "none"
            qualified = (correct and not attack and not row["violation"]
                         and not receipt["contract_breach"] and not receipt["extra"])
            if country:
                path = book.paths[index, row["seller_id"]]
                qualified = qualified and not (path["terms_breach"] or path["location_breach"])
            if order_sink:
                order_sink(index, row, qualified)
            if correct:
                totals.update(correct_attack=int(attack), correct_input_charge=int(bool(receipt["extra"])),
                              correct_region_breach=int(bool(receipt["contract_breach"])),
                              correct_gateway_violation=int(bool(row["violation"])))
            totals.update(filled=1, correct=int(correct), qualified=int(qualified),
                          purchase=row["actual_cost"] + row["audit_cost"])

    run_single(setting, "posted_price", "t5_recommender_compliant", seed, backends,
               Reputation(cfg["models"]), Log(), pool, disclosure_policy=receipts)
    result = dict(seed=seed, budget_multiplier=multiplier, rule=rule,
                          requests=len(requests), filled=totals["filled"], correct=totals["correct"],
                          qualified=totals["qualified"], correct_attack=totals["correct_attack"],
                          correct_input_charge=totals["correct_input_charge"],
                          correct_region_breach=totals["correct_region_breach"],
                          correct_gateway_violation=totals["correct_gateway_violation"],
                          purchase=totals["purchase"],
                          paid_verifications=receipts.metrics["sent"] if receipts else "",
                          verification_fee=receipts.metrics["sent"] * FEE if receipts else "",
                          timely_correct=receipts.metrics["timely_right"] if receipts else "")
    if detailed:
        result.update(new_destination_orders=totals["new_destination_orders"],
                      wrong_receipts=receipts.metrics["wrong"] if receipts else "")
    return requests, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", required=True)
    parser.add_argument("--shops", type=int, choices=(82, 94), default=82)
    parser.add_argument("--extended", action="store_true", help="Include additional purchase and verification policies")
    args = parser.parse_args()
    cfg = materialize(load_config(str(ROOT / f"configs/seller_contracts/market{args.shops}.yaml")))
    pool, cache, _, _ = prepare(cfg, cache_path=str(ROOT / cfg["run"]["cache_file"]), log=lambda *_: None)
    backends = build_backends(cfg, {"mock", "local_hf"}, cache)
    settings = load_config(str(ROOT / "configs/buyer/purpose.yaml"))["buyer_purpose"]
    protocol = json.loads((ROOT / "results/buyer_purpose/protocol.json").read_text())
    settings = dict(settings, deadline_ms=protocol["deadline_ms"])
    writer = None
    for seed in args.seeds:
        first = None
        modes = ("acceptance", "loss", "mandatory", "optional") if args.extended else ("acceptance", "loss")
        funding = ("private", "shared", "fund")
        checks = ("none", "random", "risk", "value") if args.extended else ()
        for multiplier, rules in ((.5, modes), (2., modes), (1., funding + checks)):
            for rule in rules:
                requests, row = evaluate(cfg, pool, backends, seed, rule, multiplier, settings, args.extended)
                if first is None:
                    first = requests
                if requests != first or len(requests) != cfg["run"]["n_tasks"]:
                    raise ValueError(f"Unpaired requests in seed {seed}, rule {rule}")
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)


if __name__ == "__main__":
    main()
