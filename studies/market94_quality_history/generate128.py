import sys
from fee_quote import prepare_panel
from tokenmarket.cache import OutputCache
from tokenmarket.precompute import precompute
weights,slot,dest=sys.argv[1:]
cfg,pool,_,_=prepare_panel()
tasks=sorted((t for t in pool if t.difficulty==3),key=lambda t:(len(t.question),t.task_id))
assert len(tasks)==24
cfg['sellers']=[dict(backend='local_hf',actual_model=weights)]
cfg['backends']['local_hf'].update(max_new_tokens=128,num_threads=8)
precompute(cfg,OutputCache(dest),tasks[16*int(slot):16*(int(slot)+1)])
