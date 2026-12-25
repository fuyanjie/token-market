"""Fixed-wallet paired sensitivity analysis on the joint panel."""
import json, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import blind
from blind import board
from isolation import isolated

def run(ratio):
    folder=Path(sys.argv[1]).resolve()
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(blind.read(folder/'tasks.jsonl'),seeds)
    paths=[folder/f for f in ('seeds.json','tasks.jsonl','3B.jsonl','7B.jsonl','joint/orders.csv')]
    out=folder/'price_sweep'/str(ratio)
    out.mkdir(parents=True,exist_ok=True)
    with isolated(board,blind.payload,paths) as decide:
        board.main(tasks=board.load_long_tasks(str(paths[1])),cache_dir=folder,seeds=seeds,
                   out=out,masked=True,decision=decide,seven_tenths=ratio)
    if ratio==20:
        for file in ('orders.csv','markets.csv','summary.csv'):
            assert (out/file).read_bytes()==(folder/'joint'/file).read_bytes(),file
    print('complete',ratio,flush=True)

if __name__=='__main__':
    run(20)
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(run,(10,11,14,16)))
