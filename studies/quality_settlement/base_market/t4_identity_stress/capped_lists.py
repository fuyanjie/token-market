"""Compare mandatory and evidence-limited top-ten lists from the archived stress panel."""
import csv
import gzip
from collections import Counter, defaultdict
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTCOMES = ("hit", "active_false", "idle")


def save(name, rows):
    with (HERE / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    lists = defaultdict(list)
    with gzip.open(HERE / "paired_sellers.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            lists[row["seed"], row["buyer"]].append(row)

    assert len(lists) == 48 * 6
    details = []
    for (seed, buyer), sellers in sorted(lists.items()):
        assert len({s["seller"] for s in sellers}) == len(sellers) == 40
        totals = {rule: Counter() for rule in ("mandatory", "capped")}
        eligible_count = 0
        for s in sellers:
            eligible = int(s["flags"]) > 0 or float(s["error_score"]) > 0
            eligible_count += eligible
            # Eligible stores form a prefix of the archived ranking, including all ties
            # at a positive cutoff. Removing the rest preserves its tie probabilities.
            original = float(s["identity_errors_p"])
            totals["mandatory"][s["outcome"]] += original
            if eligible:
                totals["capped"][s["outcome"]] += original
        for rule, counts in totals.items():
            size = sum(counts.values())
            assert isclose(size, 10 if rule == "mandatory" else min(10, eligible_count), abs_tol=1e-10)
            details.append(dict(seed=seed, buyer=buyer, rule=rule, checked=size,
                                **{k: counts[k] for k in OUTCOMES}))
    save("capped_buyer_lists.csv", details)

    summary = []
    for rule in ("mandatory", "capped"):
        group = [r for r in details if r["rule"] == rule]
        row = dict(rule=rule, lists=len(group))
        for k in ("checked", *OUTCOMES):
            row[k] = sum(r[k] for r in group) / len(group)
        row["precision"] = row["hit"] / row["checked"]
        row["empty_lists"] = sum(r["checked"] == 0 for r in group)
        summary.append(row)
    with (HERE / "summary.csv").open() as f:
        baseline = next(r for r in csv.DictReader(f) if r["rule"] == "identity_and_errors")
    assert all(isclose(summary[0][k], float(baseline[k])) for k in OUTCOMES)
    save("capped_summary.csv", summary)


if __name__ == "__main__":
    main()
