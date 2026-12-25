import json,sys
from tokenmarket.config import load_config
from tokenmarket.tasks import load_long_tasks
from tokenmarket.cache import OutputCache
from tokenmarket.precompute import precompute
weights,cap,slot,output=sys.argv[1:]
ids={r['id'] for r in map(json.loads,open('orders.jsonl')) if r['split']=='history'}
tasks=[t for t in load_long_tasks('orders.jsonl') if t.task_id in ids]
assert len(tasks)==48
c=load_config('configs/default.yaml')
c['sellers']=[dict(backend='local_hf',actual_model=weights)]
c['backends']['local_hf'].update(long_max_new_tokens=int(cap),num_threads=8)
precompute(c,OutputCache(output),tasks[16*int(slot):16*(int(slot)+1)])
