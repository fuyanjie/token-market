"""Prepare independent FinQA calculations and reconcile them before compiling a private market."""

import argparse
import json
import hashlib
import math
from collections import Counter
from pathlib import Path

from trials.paths import HISTORY, load

PRIVATE = HISTORY / "private"
WORK = HISTORY / "work"

TEMPLATE = Path(__file__).resolve().parents[1] / "adjudication" / "template.html"


def questions(part):
    guard(part)
    if part == "sample":
        return {
            "sample.fin.00": dict(
                q="By what percentage did revenue grow from 2024 to 2025?",
                grid="USD in millions | 2025 | 2024\nRevenue | 150 | 120\nOperating costs | 95 | 84",
                notes="Revenue is reported on the same basis for both years.",
            ),
            "sample.fin.01": dict(
                q="What was the net change in the number of active members between 2024 and 2025?",
                grid="Members | 2025 | 2024\nActive | 312 | 340\nOn leave | 47 | 22",
                notes="Counts are measured at the end of each year. The requested change is signed.",
            ),
            "sample.fin.02": dict(
                q="How many offices opened during fiscal 2025?",
                grid="Offices | 2025 | 2024\nAt the close of the fiscal year | 54 | 50",
                notes="The company both opened and closed offices during fiscal 2025.",
            ),
        }
    cards = load(WORK / f"{part}_active.json")
    items = {
        k: {field: card[field] for field in ("q", "grid", "notes")}
        for k, card in cards.items()
        if card["kind"] == "fin"
    }
    if len(items) != 24:
        raise ValueError("Expected 24 FinQA reports")
    return items


def guard(part):
    if part not in ("develop", "sample"):
        raise ValueError(
            "Only the synthetic exercise or the previously adjudicated development set is allowed"
        )


def originals(part):
    guard(part)
    if part == "sample":
        return {
            "sample.fin.00": dict(answer="25%", exe_ans=0.25, program="divide(subtract(150,120),120)"),
            "sample.fin.01": dict(answer="28", exe_ans=28, program="subtract(340,312)"),
            "sample.fin.02": dict(answer="4", exe_ans=4, program="subtract(54,50)"),
        }
    # The development exercise uses the published task selection, including replacement reports.
    refs = load(PRIVATE / f"{part}_adjudicated.json")
    for key in refs:
        if ".fin." in key:
            refs[key] = {k: refs[key][k] for k in ("answer", "exe_ans", "program")}
    return refs


def values(row):
    from trials.labels import fin_value

    items = [fin_value(t, True) for t in row["expression"].split("|")]
    if any(t is None or (type(t) in (int, float) and not math.isfinite(t)) for t in items):
        return []
    return list(dict.fromkeys(items))


def compatible(ref, row):
    from trials.labels import agreement, fin_pair, match_fin

    v = values(row)
    return (
        len(v) == 1
        and not row["exact"]
        and agreement(ref) in ("agree", "rounding")
        and any(match_fin(v[0], y) for y in fin_pair(ref))
    )


def accepted(ref, row):
    from trials.labels import fin_pair

    if not row["reason"].strip():
        raise ValueError("缺少报表依据")
    choice = row["choice"]
    if choice == "source" and compatible(ref, row):
        return dict(ref, checked=list(dict.fromkeys(fin_pair(ref))))
    if choice == "calculate" and (v := values(row)):
        result = dict(ref, checked=v, step_expression=row["expression"].split("|")[0].strip())
        if row["exact"]:
            if not all(isinstance(t, (int, float)) and float(t).is_integer() for t in v):
                raise ValueError("精确计数须为整数")
            result["exact_integer"] = True
        return result
    raise ValueError("待裁定，或所选口径与独立计算不符")


def form_data(part, step, items, path):
    data = load(path)
    if data["part"] != part or data["step"] != step or set(data["rows"]) != set(items):
        raise ValueError("请使用同一组、同一阶段的复核表")
    for k, r in data["rows"].items():
        allowed = ["calculate", "hold"] + ([] if step == "blind" else ["source"])
        if (
            not isinstance(r, dict)
            or set(r) != {"expression", "reason", "choice", "exact"}
            or type(r["exact"]) is not bool
            or r["choice"] not in allowed
            or any(not isinstance(r[x], str) or len(r[x]) > 4096 for x in ("expression", "reason"))
        ):
            raise ValueError(f"{k} 复核字段不合法")
    return data["rows"]


def compare(items, refs, rows):
    for key, item in items.items():
        r, ref = rows[key], refs[key]
        if not (r["reason"].strip() and (r["choice"] == "hold" or values(r))):
            raise ValueError(f"{key} 缺少有效的计算或依据，材料不足时请勾选待裁定并说明")
        auto = r["choice"] != "hold" and compatible(ref, r)
        item["comparison"] = dict(
            answer=ref["answer"],
            execution=ref["exe_ans"],
            program=ref["program"],
            expression=r["expression"],
            reason=r["reason"],
            calculated=values(r),
        )
        item["entry"] = dict(r, choice="source" if auto else "hold")


def finish(refs, rows):
    errors = {}
    updated = refs.copy()
    for key, row in rows.items():
        try:
            updated[key] = accepted(refs[key], row)
        except ValueError as e:
            errors[key] = str(e)
    if errors:
        raise ValueError(errors)
    return updated


def verify_pair(part, items, blind, comparison, outcome):
    """Check provenance inside the private workspace. This operation cannot authorize scoring."""
    refs = originals(part)
    first = form_data(part, "blind", items, blind)
    compare(items, refs, first)
    later = form_data(part, "compare", items, comparison)
    checked = finish(refs, later)
    if load(outcome) != {k: checked[k] for k in items}:
        raise ValueError("裁定文件与最后一次报表复核不一致")
    changes = sum(any(first[k][a] != later[k][a] for a in ("expression", "exact")) for k in later)
    return dict(
        group=part,
        reports=len(items),
        changed=changes,
        initially_held=sum(x["entry"]["choice"] == "hold" for x in items.values()),
        sha256={
            name: hashlib.sha256(p.read_bytes()).hexdigest()
            for name, p in zip(("first", "comparison", "calculated"), (blind, comparison, outcome))
        },
        signed_by_independent_person=False,
        permitted_to_score=False,
    )


def render(part, step, items):
    data = json.dumps(dict(part=part, step=step, items=items), ensure_ascii=False)
    return TEMPLATE.read_text(encoding="utf-8").replace("__REVIEW_DATA__", data.replace("<", r"\u003c"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("step", choices=("blind", "compare", "finish"))
    p.add_argument("part", choices=("develop", "sample"))
    p.add_argument("--form", type=Path, help="JSON exported by the preceding step")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.part != "sample" and any(
        Path("private").resolve() not in file.resolve().parents
        for file in (a.out, a.form)
        if file is not None
    ):
        p.error("Development outputs must stay in this version's private directory")
    items = questions(a.part)
    if a.step != "blind":
        if a.form is None:
            p.error("Provide the completed --form from the previous step")
        prev = "blind" if a.step == "compare" else "compare"
        rows = form_data(a.part, prev, items, a.form)
        refs = originals(a.part)
        if a.step == "compare":
            compare(items, refs, rows)
        else:
            approved = finish(refs, rows)
            with a.out.open("x", encoding="utf-8") as f:
                json.dump({k: approved[k] for k in rows}, f, ensure_ascii=False)
            print(a.part, len(rows), "reports", dict(Counter(r["choice"] for r in rows.values())))
            return
    with a.out.open("x", encoding="utf-8") as f:
        f.write(render(a.part, a.step, items))
    print(a.part, a.step, len(items), "reports", a.out)


if __name__ == "__main__":
    main()
