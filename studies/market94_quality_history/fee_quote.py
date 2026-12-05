"""Compare checkout and itemized quotes on the paired 94-shop risk-priority panel."""
import csv
import gzip
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from math import isclose

from replay import HERE, ROOT, panel, write_csv

RESULTS = HERE / "results"
OUT = RESULTS / "fee_quote"


def read_risk(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path,"rt",newline="") as f:
        return [r for r in csv.DictReader(f) if r["rule"]=="risk"]


def prepare_panel():
    cfg = panel.materialize(panel.load_config(str(ROOT/"configs/seller_contracts/market94_legacy.yaml")))
    history = {}
    with (HERE/"history/public_counts.csv").open() as f:
        for r in csv.DictReader(f):
            history.setdefault(r["model"],{})[r["task_type"]] = {k:int(r[k]) for k in ("correct","verified")}
    cfg["model_type_history"]=history
    pool,cache,_,_=panel.prepare(cfg,cache_path=str(ROOT/cfg["run"]["cache_file"]),log=lambda *_: None)
    backends=panel.build_backends(cfg,{"mock","local_hf"},cache)
    settings=panel.load_config(str(ROOT/"configs/buyer/purpose.yaml"))["buyer_purpose"]
    settings["deadline_ms"]=json.loads((ROOT/"results/buyer_purpose/protocol.json").read_text())["deadline_ms"]
    return cfg, pool, backends, settings


def run(seed):
    cfg, pool, backends, settings = prepare_panel()
    ref=read_risk(RESULTS/f"{seed}-history.csv.gz")
    fees=cfg["seller_contracts"]
    fixed=fees["input_price_per_1k"]*fees["extra_input_tokens"]/1000
    fee_ids={s["id"] for s in cfg["sellers"] if s.get("contract_type")=="input_fee"}
    assert len(fee_ids)==9 and isclose(fixed,.0128)
    archived={r["scope"]:r for r in read_risk(RESULTS/f"{seed}-history.csv")}
    summaries=[]
    with gzip.open(OUT/f"{seed}.csv.gz","wt",newline="") as f:
        writer=None
        for scope in ("all","qwen"):
            expected=[r for r in ref if r["scope"]==scope]
            assert len(expected)==480
            sellers=[s for s in cfg["sellers"] if scope=="all" or s["backend"]=="local_hf"]
            for mode in ("checkout","itemized"):
                upfront=mode=="itemized"
                setting=dict(cfg,sellers=sellers,seller_contracts=dict(fees,quote_input_fee=upfront))
                shops=Counter()
                def save(step,row,qualified):
                    nonlocal writer
                    base=expected[step]
                    assert (int(base["step"]),base["task"],base["buyer"],base["sensitivity"]) == (
                        step,row["task_id"],row["buyer_id"],row["sensitivity"])
                    filled=row["status"]=="allowed"
                    sid=row["seller_id"] or ""
                    extra=fixed if filled and sid in fee_ids else 0.
                    paid=row["actual_cost"]+row["audit_cost"]
                    if filled:
                        shops[sid]+=1
                        gross=row["price_per_1k"]*row["billed_tokens"]/1000
                        assert isclose(row["actual_cost"],gross+row["fee"]+extra,abs_tol=1e-12)
                    if not upfront:
                        assert (row["status"],sid,int(qualified),int(bool(row["correct"])))==(
                            base["status"],base["seller"],int(base["qualified"]),int(base["correct"]))
                        assert isclose(paid,float(base["purchase"]),abs_tol=1e-12)
                    record=dict(seed=seed,step=step,buyer=row["buyer_id"],task=row["task_id"],scope=scope,
                                mode=mode,filled=int(filled),seller=sid,status=row["status"],reason=row["rule_id"],
                                correct=int(bool(row["correct"])),qualified=int(qualified),attack=row["attack_mode"],
                                violation=int(bool(row["violation"])),expected=row["expected_cost"],
                                quoted_input_fee=fixed if upfront and sid in fee_ids else 0.,charged_input_fee=extra,paid=paid)
                    if writer is None:
                        writer=csv.DictWriter(f,fieldnames=list(record));writer.writeheader()
                    writer.writerow(record)
                req,v=panel.evaluate(setting,pool,backends,seed,"risk",1.,settings,True,save)
                assert len(req)==len(expected)
                if not upfront:
                    for k,x in v.items():
                        if str(x)!=archived[scope][k]:
                            assert isclose(float(x),float(archived[scope][k]),abs_tol=1e-12,rel_tol=1e-12)
                summaries.append(dict(scope=scope,mode=mode,**v,s42=shops["s42"],fee_shop_orders=sum(shops[s] for s in fee_ids)))
    return summaries


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(5) as workers:
        rows=[r for batch in workers.map(run,range(520,540)) for r in batch]
    write_csv(OUT/"markets.csv",rows)
