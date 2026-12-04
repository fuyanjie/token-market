"""Exact expectations for one or two random additional checks on archived buyer lists."""
import csv
import gzip
from collections import Counter, defaultdict
from math import isclose
from statistics import mean

from capped_lists import HERE, OUTCOMES, save

METRICS = ("checked", *OUTCOMES, "past_swap_hit", "first_swap_hit")
RULES = ("capped", "plus_one", "plus_two", "mandatory")


def main():
    panels = defaultdict(list)
    with gzip.open(HERE / "paired_sellers.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            panels[row["seed"], row["buyer"]].append(row)
    with (HERE / "capped_buyer_lists.csv").open() as f:
        previous = {(r["seed"], r["buyer"], r["rule"]): r for r in csv.DictReader(f)}
    assert len(panels) == 288 and all(len({r["seller"] for r in rows}) == len(rows) == 40
                                      for rows in panels.values())
    details = []
    for (seed, buyer), rows in sorted(panels.items()):
        evidence = {r["seller"] for r in rows if int(r["flags"]) or float(r["error_score"]) > 0}
        totals = {rule: Counter() for rule in RULES}
        # All archived lists have room for both additional checks.
        assert len(evidence) <= 8
        remain = len(rows) - len(evidence)
        for r in rows:
            chosen = r["seller"] in evidence
            outcome = r["outcome"]
            actual = [outcome, "checked"]
            if outcome == "hit":
                actual.append("past_swap_hit" if int(r["previous_swap_orders"]) else "first_swap_hit")
            for rule, probability in (("capped",float(chosen)),
                                      ("plus_one",1 if chosen else 1/remain),
                                      ("plus_two",1 if chosen else 2/remain),
                                      ("mandatory",float(r["identity_errors_p"]))):
                for metric in actual:
                    totals[rule][metric] += probability
        for rule, c in totals.items():
            assert isclose(c["checked"], sum(c[k] for k in OUTCOMES))
            assert isclose(c["hit"], c["past_swap_hit"] + c["first_swap_hit"])
            if (seed, buyer, rule) in previous:
                assert all(isclose(c[k], float(previous[seed, buyer, rule][k])) for k in ("checked", *OUTCOMES))
            details.append(dict(seed=seed, buyer=buyer, rule=rule, **{k:c[k] for k in METRICS}))
        assert isclose(totals["plus_two"]["checked"] - totals["capped"]["checked"], 2)
    summary = [dict(rule=rule, **{k:mean(r[k] for r in details if r["rule"] == rule)
                                   for k in METRICS}) for rule in RULES]
    margins = [dict(slot=j, **{k:summary[j][k]-summary[j-1][k] for k in METRICS}) for j in (1, 2)]
    save("topup_buyer_lists.csv", details)
    save("topup_summary.csv", summary)
    save("topup_margins.csv", margins)


if __name__ == "__main__":
    main()
