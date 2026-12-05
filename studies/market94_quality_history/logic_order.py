"""Paired markets with equal-evidence sorting off, on all hard tasks, or on hard logic."""
import csv
import gzip
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hard_first import OUT, run, read, write_csv

ROOT = OUT.parent / "logic_order"


def main(batch, start, *, arithmetic=False):
    with ProcessPoolExecutor(5) as workers:
        runs = list(workers.map(partial(run, logic_panel=True, arithmetic_panel=arithmetic),
                                [(i, {}, {}, True) for i in range(start,start+20)]))
    folder = (ROOT.parent/"arithmetic_order" if arithmetic else ROOT)/batch
    folder.mkdir(parents=True, exist_ok=True)
    orders = [r for result in runs for r in result[1]]
    if arithmetic and start in (63000,64000):
        source = ROOT / ("original" if start==63000 else "fresh")
        baseline = read(source/"orders.csv.gz")
        assert len(orders)==len(baseline)
        for a,b in zip(baseline,orders):
            for k,v in a.items():
                if k.startswith("old_"):
                    continue
                value = b[k.replace("new_","old_")]
                assert v==("" if value is None else str(value)), k
    elif batch=="original" and (OUT.parent/"equal_order/fresh/orders.csv.gz").exists():
        baseline = read(OUT.parent/"equal_order/fresh/orders.csv.gz")
        assert len(orders)==len(baseline)
        for a,b in zip(baseline,orders):
            for k,v in a.items():
                value = b[k.replace("new_","wide_")]
                assert v==("" if value is None else str(value)), k
    for i,name in [(0,"markets"),(2,"delivered"),(3,"decisions")]:
        write_csv(folder/(name+".csv"),[r for result in runs for r in result[i]])
    with gzip.open(folder/"orders.csv.gz","wt",newline="") as f:
        writer=csv.DictWriter(f,list(orders[0]))
        writer.writeheader()
        writer.writerows(orders)
    print(batch,flush=True)


if __name__=="__main__":
    main("original",63000)
    main("fresh",64000)
