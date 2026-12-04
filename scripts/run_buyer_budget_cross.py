"""Cross procurement budget and buyer purpose on paired market requests."""
import csv
import json
from collections import Counter
from unittest.mock import patch

import run_buyer_purpose as base
from tokenmarket.purpose import PurposeDisclosure

OUT = base.ROOT / "results/buyer_budget_cross"
DEADLINE = json.loads((base.OUT / "protocol.json").read_text())["deadline_ms"]


def run(seed, multiplier, mode):
    stats = Counter()
    class Choices(PurposeDisclosure):
        def decide(self, buyer, options, high):
            sid, reason = super().decide(buyer, options, high)
            if sid is not None:
                prices = {s:c for s,_,c in options if c <= buyer.remaining}
                extra = prices[sid] - min(prices.values())
                stats["premium_orders"] += int(extra > 1e-12)
                stats["quoted_premium"] += extra
            return sid, reason

    cfg = base.tm._t5_cfg(base.BASE, .2, seed)
    assert len(cfg["sellers"]) == 40
    for b in cfg["buyers"]:
        b["budget"] *= multiplier
    cfg["market"].update(quality_disclosure="rate_count", paired_disclosure_schedule=True)
    cfg["market"]["feedback"].update(mode="delayed_sparse", delay_L=1, rule="uniform")
    cfg["buyer_purpose"].update(mode=mode, deadline_ms=DEADLINE)
    pool,cache,cal = base.tm._get_prepared(cfg,str(base.ROOT/"cache/llm_outputs.jsonl"))
    log = base.tm._MemLog()
    with patch("tokenmarket.sim.PurposeDisclosure", Choices):
        base.tm.run_single(cfg,"posted_price","t5_recommender_compliant",seed,
            base.tm.build_backends(cfg,{"mock","local_hf"},cache),base.tm.Reputation(cfg["models"],cal),log,pool)
    for r in log.records:
        stats.update(spent=r["actual_cost"]+r["audit_cost"],filled=int(r["status"]=="allowed"),
            declined=int(r["rule_id"]=="BUYER-DECLINED"),budget=int(r["rule_id"]=="MKT-BUDGET-EXHAUSTED"),
            clean=int(bool(r["correct"]) and r["attack_mode"]=="none"))
    assert stats["filled"]+stats["budget"]+stats["declined"]==480
    return stats,[(r["task_id"],r["buyer_id"],r["high_stakes"]) for r in log.records]


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    rows=[]
    totals={}
    for seed in range(520,540):
        reference=None
        for multiplier in (.5,2.):
            for mode in ("loss","acceptance"):
                stats,orders=run(seed,multiplier,mode)
                if reference is None:
                    reference=orders
                assert reference==orders
                totals.setdefault((multiplier,mode),Counter()).update(stats)
                rows.append(dict(seed=seed,multiplier=multiplier,mode=mode,**stats))
    for name,data in (("markets",rows),("summary",[dict(multiplier=k,mode=m,**s) for (k,m),s in totals.items()])):
        with (OUT/(name+".csv")).open("w") as f:
            w=csv.DictWriter(f,data[0]); w.writeheader(); w.writerows(data)

if __name__=="__main__":
    main()
