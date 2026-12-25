"""Attribute differences between two archived seller rankings; no market generation."""
import csv
import gzip
import math
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    with (gzip.open if name.endswith(".gz") else open)(HERE/name,"rt") as f:
        return list(csv.DictReader(f))


def save(name,rows):
    with (gzip.open if name.endswith(".gz") else open)(HERE/name,"wt") as f:
        w=csv.DictWriter(f,rows[0])
        w.writeheader()
        w.writerows(rows)


def main():
    orders=read("evaluator_trades.csv.gz")
    seen=set()
    for r in orders:
        assert (r["seed"],r["step"]) not in seen
        seen.add((r["seed"],r["step"]))
    truth=defaultdict(Counter)
    for r in orders:
        period="past" if int(r["step"])<320 else "future"
        truth[r["seed"],r["seller"]][period+"_trades"]+=1
        truth[r["seed"],r["seller"]][period+"_swaps"]+=int(r["swap"])
    signals=defaultdict(Counter)
    def key(r):
        return (r["seed"],r["buyer"],r["seller"])
    for r in read("buyer_evidence.csv.gz"):
        c=signals[key(r)]
        c["flags"]+=int(r["comparison"]=="alternate")
        if r["receipt_at"]:
            assert int(r["receipt_at"])<=320
            c["receipts"]+=1
            c["wrong"]+=int(r["receipt_wrong"])
    rankings=read("rankings.csv.gz")
    a={key(r):r for r in rankings if r["rule"]=="errors"}
    b={key(r):r for r in rankings if r["rule"]=="identity_and_errors"}
    assert a.keys()==b.keys() and len(a)==48*6*40
    details=[]
    movements=defaultdict(Counter)
    false_table=defaultdict(Counter)
    lists=defaultdict(Counter)
    for ks,first in a.items():
        seed,buyer,seller=ks
        second=b[ks]
        sig=signals[ks]
        t=truth[seed,seller]
        left=float(first["selected"])
        right=float(second["selected"])
        delta=right-left
        score=float(first["error_score"])
        assert score==float(second["error_score"])
        flag=bool(sig["flags"])
        assert flag==bool(int(second["flag"]))
        assert (not flag or t["past_swaps"]) and (right==1 if flag else delta<=1e-12)
        outcome="hit" if t["future_swaps"] else "active_false" if t["future_trades"] else "idle"
        route=("identity" if flag else "positive_score" if score>0 else "negative_score" if score<0
               else "neutral_with_receipts" if sig["receipts"] else "neutral_no_receipt")
        receipt="wrong" if sig["wrong"] else "correct_only" if sig["receipts"] else "no_receipts"
        past="previous_swap" if t["past_swaps"] else "no_previous_swap"
        row=dict(seed=seed,buyer=buyer,seller=seller,errors_p=left,identity_errors_p=right,delta=delta,
                 previous_swap_orders=t["past_swaps"],future_swap_orders=t["future_swaps"],
                 future_filled=t["future_trades"],outcome=outcome,route=route,receipt_group=receipt,
                 error_score=score,flags=sig["flags"],visible_receipts=sig["receipts"],visible_wrong=sig["wrong"])
        details.append(row)
        for k in (("all","all"),("outcome",outcome),("route_"+outcome,route),
                  ("identity_receipts_"+outcome if flag else "unflagged_receipts_"+outcome,receipt),
                  ("prior_"+outcome,past),("by_past_and_flag_"+outcome,past+"_"+str(flag))):
            movements[k].update(left=left,right=right,gain=max(delta,0),loss=max(-delta,0))
        if outcome=="active_false":
            false_table[route,past].update(left=left,right=right)
        lists[seed,buyer].update(left=left,right=right)
    assert all(math.isclose(c["left"],10) and math.isclose(c["right"],10) for c in lists.values())
    denom=len(lists)
    summary={r["rule"]:r for r in read("summary.csv")}
    for outcome in ("hit","active_false","idle"):
        for side,rule in (("left","errors"),("right","identity_and_errors")):
            assert math.isclose(movements["outcome",outcome][side]/denom,float(summary[rule][outcome]))
    save("paired_sellers.csv.gz",details)
    save("list_movements.csv",[dict(group=k,category=v,**{n:c[n]/denom for n in ("left","right","gain","loss")},
                                         net=(c["right"]-c["left"])/denom) for (k,v),c in movements.items()])
    save("false_sources.csv",[dict(entry=k,past=v,errors=c["left"]/denom,identity_errors=c["right"]/denom)
                              for (k,v),c in sorted(false_table.items())])


if __name__=="__main__":
    main()
