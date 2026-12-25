import os,sys,json
from pathlib import Path
base=Path(__file__).resolve().parent
model,slot,start=sys.argv[1:]
slot=int(slot); start=int(start)
os.sched_setaffinity(0,range(start,start+8))
sys.path.insert(0,str(base.parents[1]))
from tokenmarket.config import load_config
from tokenmarket.cache import OutputCache
from tokenmarket.tasks import load_long_tasks
from tokenmarket.precompute import precompute
os.chdir(base)
cfg=load_config(str(base.parents[1]/'configs/default.yaml'))
cfg['backends']['local_hf']['long_max_new_tokens']=1024
cfg['sellers']=[dict(backend='local_hf',actual_model=model)]
tasks=load_long_tasks(str(base/'orders.jsonl'))[16*slot:16*(slot+1)]
dest=base/'outputs'/('3b' if '3B' in model else '7b')/f'{slot}.jsonl'
dest.parent.mkdir(parents=True,exist_ok=True)
precompute(cfg,OutputCache(str(dest)),tasks)
