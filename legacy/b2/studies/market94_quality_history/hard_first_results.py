"""Verify delivered signals and identify same-round capacity conflicts in paired orders."""
from collections import Counter, defaultdict
from decimal import Decimal

from hard_first import AuditInbox, OUT, SEEDS, panel, read, write_csv
from replay import ROOT, HERE

TARGETS = {("537","394"), ("537","412"), ("538","388")}


def delta(r):
    return int(r["new_qualified"]) - int(r["old_qualified"])


def analyze(batch, cfg, history, root=OUT):
    folder = root / batch
    shops = {s["id"]:s for s in cfg["sellers"]}
    buyers = {b["id"]:b for b in cfg["buyers"]}
    rep = panel.Reputation(cfg["models"])
    groups = defaultdict(list)
    refs = {}
    totals = defaultdict(Counter)
    for r in read(folder/"markets.csv"):
        refs[r["scope"],r["seed"],r["mode"]] = r
        g = totals[r["scope"],r["mode"]]
        for k in ("requests","filled","correct","qualified","correct_attack","correct_region_breach","paid_verifications"):
            g[k] += int(r[k])
        for k in ("purchase","verification_fee"):
            g[k] += Decimal(r[k])
        g["total"] = g["purchase"] + g["verification_fee"]
    for r in read(folder/"orders.csv.gz"):
        groups[r["scope"],r["seed"]].append(r)
    decisions = {(r["scope"],r["seed"],r["step"]):r for r in read(folder/"decisions.csv")}
    delivered = defaultdict(list)
    for e in read(folder/"delivered.csv"):
        delivered[e["scope"],e["seed"]].append(e)

    conflicts, targets = [], []
    breakdown = defaultdict(Counter)
    for (scope,seed),rows in groups.items():
        assert [int(r["step"]) for r in rows] == list(range(480))
        inbox = AuditInbox(int(seed), check_all_hard=True)
        market = panel.Market(int(seed),"risk",risk_receipts_by_type=True,audit_inbox=inbox)
        market.priors = {}
        spent = Counter()
        for i,r in enumerate(rows):
            market.deliver([])
            b, old, new = r["buyer"], r["old_seller"],r["new_seller"]
            hard = r["difficulty"]=="3"
            decision = decisions.pop((scope,seed,str(i)),None)
            assert bool(decision) == (hard and r["new_filled"]=="1")
            if decision:
                assert decision["buyer"]==b and decision["chosen"]==new
                if "discounted_winner" in decision:
                    assert inbox.evidence(b,new)==inbox.evidence(b,decision["discounted_winner"])
                for label in ("first","proposed","chosen"):
                    sid = decision[label]
                    assert inbox.hard_count[b,sid] == int(decision[label+"_hard_count"])
                    assert inbox.hard_flags[b,sid] == int(decision[label+"_hard_flags"])
                    assert inbox.hard_risk(b,sid) == float(decision[label+"_risk"])

            def prior(sid):
                model = shops[sid]["claimed_model"]
                e = history[model, r["kind"]]
                return (int(e["correct"])+5*rep.accuracy(model,int(r["difficulty"])))/(int(e["verified"])+5)

            def score(mode):
                sid = r[mode+"_seller"]
                q = market.quality(b,sid,prior(sid),r["kind"])[0]
                risk = inbox.hard_risk(b,sid) if hard else inbox.discount(b,sid)
                price = float(r[mode+"_expected"])
                return buyers[b]["value_per_correct"]*(q*(1-risk))-price, -price, sid

            if scope=="qwen" and (seed,str(i)) in TARGETS:
                targets.append(dict(**r,hard_count=decision["chosen_hard_count"],
                    hard_flags=decision["chosen_hard_flags"],risk=decision["chosen_risk"],
                    first=decision["first"],next_item=rows[i+1]["item"],next_delta=delta(rows[i+1])))

            # The old shop was admissible for this identical request. On the observed conflicts
            # it has no location-based exclusion or changing price. Check affordability and rank
            # using the new buyer's history, as if one additional slot were available.
            if delta(r)<0 and old != new:
                earlier = [t for t in rows[i-i%10:i] if t["new_seller"]==old]
                rescued = [t for t in earlier if t["old_seller"]!=old and delta(t)>0]
                if len(earlier)==shops[old]["capacity_per_round"] and rescued:
                    assert shops[old].get("contract_type")!="region" and shops[old]["jurisdiction"] in ("SG","BR","CN")
                    remaining = buyers[b]["budget"]*cfg["market"]["budget_multiplier"]-spent[b]
                    affordable = remaining >= float(r["old_expected"])
                    wins = affordable and (not new or score("old")>score("new"))
                    t = rescued[-1]
                    conflicts.append(dict(scope=scope,seed=seed,gain_step=t["step"],gain_item=t["item"],
                        gain_buyer=t["buyer"],gain_difficulty=t["difficulty"],full_shop=old,loss_step=i,
                        loss_item=r["item"],loss_buyer=b,loss_difficulty=r["difficulty"],replacement=new,
                        loss_attack=r["new_attack"],loss_correct=r["new_correct"],adjacent=int(i==int(t["step"])+1),
                        prior_sales=" ".join(x["step"] for x in earlier),remaining=remaining,
                        old_quote=r["old_expected"],old_score=score("old")[0],new_score=score("new")[0] if new else "",
                        old_wins_with_one_slot=int(wins)))

            old_backend = shops[old]["backend"] if old else "unfilled"
            new_backend = shops[new]["backend"] if new else "unfilled"
            for dim,k in (("buyer",b),("seed",seed),("difficulty",r["difficulty"]),("kind",r["kind"]),
                          ("backend",old_backend+" -> "+new_backend),("total","all")):
                breakdown[scope,dim,k].update(orders=1,gained=int(delta(r)>0),lost=int(delta(r)<0),net=delta(r))
            for mode in ("old","new"):
                totals[scope,mode]["attacks"] += r[mode+"_attack"] not in ("","none")
            if r["new_filled"]!="1":
                continue
            spent[b] += float(r["new_paid"])
            market.priors[i] = prior(new)
            market.record(dict(status="allowed",buyer_id=b,seller_id=new,task_type=r["kind"],
                correct=int(r["new_correct"]),attack_mode=r["new_attack"],actual_cost=float(r["new_paid"]),
                audit_cost=0,cross_border=bool(int(r["new_cross"]))))
            if r["new_audited"]=="1":
                inbox.send(i,b,new,bool(int(r["new_cross"])),r["new_identity"]=="True",r["new_length"]=="True",
                           int(r["difficulty"]))
        expected = delivered[scope,seed]
        assert len(inbox.delivered)==len(expected)
        for actual, stored in zip(inbox.delivered,expected):
            assert all(str(v)==stored[k] for k,v in actual.items())
        for field,metric in (("paid_verifications","sent"),("wrong_receipts","wrong"),("timely_correct","timely_right")):
            assert market.metrics[metric]==int(refs[scope,seed,"new"][field])
    assert not decisions
    for scope in ("qwen","all"):
        g = breakdown[scope,"total","all"]
        assert g["orders"]==9600 and g["net"]==totals[scope,"new"]["qualified"]-totals[scope,"old"]["qualified"]
    if root != OUT:
        # Pairwise discounted scores alone cannot identify the winning evidence group.
        for conflict in conflicts:
            del conflict["old_wins_with_one_slot"]
    if conflicts:
        write_csv(folder/"capacity_pairs.csv",conflicts)
    write_csv(folder/"breakdown.csv",[dict(scope=s,dimension=d,group=k,**g) for (s,d,k),g in sorted(breakdown.items())])
    if targets:
        write_csv(folder/"targets.csv",targets)
    return [dict(batch=batch,scope=s,mode=m,**g) for (s,m),g in totals.items()]


def main(root=OUT):
    cfg = panel.materialize(panel.load_config(str(ROOT/"configs/seller_contracts/market94.yaml")))
    assert cfg["fraud"].get("reputation_rounds",0)==0
    history = {(r["model"],r["task_type"]):r for r in read(HERE/"history/public_counts.csv")}
    write_csv(root/"comparison.csv",[r for batch in SEEDS for r in analyze(batch,cfg,history,root)])


if __name__ == "__main__":
    main()
