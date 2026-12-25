"""Paired seller-contract study on the fixed 82-shop market. Run from the repository root."""
import csv
import gzip
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tokenmarket.contracts import Contracts
from tokenmarket.roster import materialize
from tokenmarket.config import load_config
from tokenmarket.sim import prepare, build_backends, run_single
from tokenmarket.sellers import Reputation


OUT = ROOT / "results/seller_contracts82"


class BuyerPolicy:
    def __init__(self, seed):
        self.seed = seed

    def choose(self, run, rnd, task, buyer, candidates):
        # Stable lottery over feasible offers; no evaluator outcomes enter selection.
        return min(candidates, key=lambda s:random.Random(f"choice-{self.seed}-{task.task_id}-{s.id}").random())

    def on_round(self, rnd): pass
    def after_task(self, rnd, lines): pass


def save(path, rows):
    with path.open("w") as f:
        w=csv.DictWriter(f,rows[0]); w.writeheader(); w.writerows(rows)


def main():
    cfg=materialize(load_config("configs/seller_contracts/market82.yaml"))
    old=materialize(load_config("configs/v1.0/scale.yaml"))
    assert cfg["sellers"][:40]==old["sellers"] and len({s["id"] for s in cfg["sellers"]})==82
    OUT.mkdir(parents=True,exist_ok=True)
    save(OUT/"prices.csv",[dict(id=s["id"],region=s["jurisdiction"],model=s["claimed_model"],role=s.get(
        "contract_type",",".join(s.get("strategy",{}).get("attack_modes",[])) or "honest"),
        output_per_1k=s["price_per_1k"],extra_input_per_1k=cfg["seller_contracts"]["input_price_per_1k"]
        if s.get("contract_type")=="input_fee" else 0,capacity=s["capacity_per_round"]) for s in cfg["sellers"]])
    pool,cache,stats,_=prepare(cfg,log=lambda *a:None)
    be=build_backends(cfg,{"local_hf","mock"},cache)
    rep=Reputation(cfg["models"])
    summary=[]
    with gzip.open(OUT/"orders.csv.gz","wt") as f:
        writer=None
        for fee,evidence in [("base","local")]+[(a,b) for a in ("base","disclosed","checkout") for b in ("listing","receipt")]:
            totals=Counter()
            for seed in range(20):
                book=Contracts(cfg,seed,fee,evidence)
                class Log:
                    def __init__(self): self.rows=[]
                    def write(self,r): self.rows.append(r)
                log=Log()
                run_single(dict(cfg,seller_contract_book=book),"posted_price","t5_recommender_compliant",seed,
                           be,rep,log,pool,t5_policy=BuyerPolicy(seed))
                assert len(log.rows)==480
                for i,r in enumerate(log.rows):
                    filled=int(r["status"]=="allowed")
                    a=book.audit.get(i,{})
                    ok=int(filled and r["correct"])
                    breach=a.get("contract_breach",0)
                    clean=int(ok and not breach and not r.get("violation") and r["attack_mode"]=="none"
                              and not a.get("extra",0))
                    row=dict(fee=fee,evidence=evidence,seed=seed,step=i,task=r["task_id"],buyer=r["buyer_id"],
                        seller=r.get("seller_id"),filled=filled,correct=ok,qualified=clean,
                        correct_breach=ok*breach,paid=r.get("actual_cost",0) or 0,
                        budget_block=int(not filled and r.get("rule_id")=="MKT-BUDGET-EXHAUSTED"),
                        remaining=r["budget_remaining"],extra=a.get("extra",0),breach=breach,
                        promised_region=a.get("promised_region"),actual_region=a.get("actual_region"),
                        destination_allowed=a.get("destination_allowed"),receipt_at=a.get("due"),
                        timely=a.get("timely",0))
                    if writer is None:
                        writer=csv.DictWriter(f,row);writer.writeheader()
                    writer.writerow(row)
                    totals.update({k:row[k] for k in ("filled","correct","qualified","paid","extra","breach","correct_breach","budget_block","timely")})
                    totals["requests"]+=1
                    totals["correct_no_legacy_attack"]+=int(ok and r["attack_mode"]=="none" and not r.get("violation"))
                    totals["extra_orders"]+=int(row["extra"]>0)
            summary.append(dict(fee=fee,evidence=evidence,**totals))
    save(OUT/"summary.csv",summary)


if __name__=="__main__": main()
