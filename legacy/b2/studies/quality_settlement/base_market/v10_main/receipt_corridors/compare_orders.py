"""Account for clean deliveries and CN-to-SG proofs on the paired archived requests."""
import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def save(name, rows):
    with (HERE / name).open("w") as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def proof_status(order):
    if order["destination"] != "SG":
        return "other_route" if order["filled"] else "unfilled"
    if not order["selected"]:
        return "unselected"
    if not order["receipt"]:
        return "no_return"
    if int(order["receipt"]) > int(order["expiry"]):
        return "late"
    return "proof" if order["correct"] else "timely_wrong"


def main():
    scenarios = defaultdict(dict)
    with gzip.open(HERE / "orders.csv.gz", "rt") as stream:
        for r in csv.DictReader(stream):
            key = int(r["seed"]), int(r["step"])
            for k in ("filled","selected","correct","clean","proof"):
                r[k] = int(r[k])
            panel = scenarios[r["scenario"]]
            assert key not in panel
            panel[key] = r
    old, new = scenarios["uniform"], scenarios["directional"]
    assert old.keys() == new.keys() and len(old) == 9600

    buyers, routes, switches = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    reasons, proof_orders, ledger = Counter(), [], []
    for key in sorted(old):
        a, b = old[key], new[key]
        for k in ("origin","buyer","task","kind"):
            assert a[k] == b[k]
        origin, buyer = a["origin"], a["buyer"]
        delivery = ("same" if a["seller"] == b["seller"] else "switch") if a["filled"] and b["filled"] else (
            "gained" if b["filled"] else "lost" if a["filled"] else "neither")
        change = b["clean"]-a["clean"]
        buyers[buyer].update(old_clean=a["clean"], new_clean=b["clean"])
        buyers[buyer][delivery] += change
        buyers[buyer][delivery+"_orders"] += 1
        if delivery == "switch":
            routes[origin,a["destination"]]["switch_old_clean"] += a["clean"]
            routes[origin,b["destination"]]["switch_new_clean"] += b["clean"]
            counts = switches[origin,a["destination"],b["destination"]]
            counts.update(orders=1,rescued=int(change>0),lost=int(change<0),net=change)
        # Assign rescued answers to the delivering route and lost answers to the former route.
        if change:
            dest = b["destination"] if change > 0 else a["destination"]
            routes[origin,dest][delivery] += change
            if delivery == "switch":
                routes[origin,dest]["switch_wins" if change>0 else "switch_losses"] += 1
        paired = dict(seed=key[0],step=key[1],buyer=buyer,task=a["task"],kind=a["kind"],origin=origin,
                      old_dest=a["destination"],new_dest=b["destination"],old_seller=a["seller"],new_seller=b["seller"],
                      path=delivery,old_clean=a["clean"],new_clean=b["clean"],clean_change=change)
        ledger.append(paired)
        if origin == "CN":
            x,y = proof_status(a),proof_status(b)
            if "proof" in (x,y):
                reasons[buyer,x,y] += 1
                proof_orders.append(dict(**paired,old_state=x,new_state=y,old_correct=a["correct"],new_correct=b["correct"],
                    old_selected=a["selected"],new_selected=b["selected"],old_close=a["close"],new_close=b["close"],
                    old_receipt=a["receipt"],new_receipt=b["receipt"],expiry=(a["expiry"] or b["expiry"])))
    assert sum(c["gained"]+c["lost"] for c in buyers.values()) == -29
    assert sum(c["switch"] for c in buyers.values()) == sum(c["net"] for c in switches.values()) == 15
    assert sum(c["new_clean"]-c["old_clean"] for c in buyers.values()) == -15
    assert sum(n for (_,x,_),n in reasons.items() if x=="proof")==14
    assert sum(n for (_,_,y),n in reasons.items() if y=="proof")==30
    save("paired_buyers.csv",[dict(buyer=b, **{k:c[k] for k in ("old_clean","new_clean","gained","lost","switch","same",
        "gained_orders","lost_orders","switch_orders","same_orders","neither_orders")}) for b,c in sorted(buyers.items())])
    save("paired_routes.csv",[dict(origin=o,destination=d,switch_route_delta=c["switch_new_clean"]-c["switch_old_clean"],
                                   **{k:c[k] for k in ("gained","lost","switch_wins","switch_losses","switch","same")})
                             for (o,d),c in sorted(routes.items())])
    save("switch_transitions.csv",[dict(origin=o,old_dest=x,new_dest=y,**c) for (o,x,y),c in sorted(switches.items())])
    save("cn_sg_proof_orders.csv",proof_orders)
    with gzip.open(HERE/"paired_requests.csv.gz","wt") as f:
        w=csv.DictWriter(f,ledger[0]);w.writeheader(); w.writerows(ledger)


if __name__ == "__main__":
    main()
