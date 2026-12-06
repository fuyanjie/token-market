"""Generate one 16-task shard for each requested cap on CPU."""
import sys
from tokenmarket.tasks import load_long_tasks
from tokenmarket.config import load_config
from tokenmarket.cache import OutputCache
from tokenmarket.precompute import precompute, LocalHFRunner

model, weights, shard, *caps = sys.argv[1:]
tasks=load_long_tasks('tasks.jsonl')[16*int(shard):16*(int(shard)+1)]
assert len(tasks)==16
cfg=load_config('configs/default.yaml')
cfg['sellers']=[dict(backend='local_hf',actual_model=f'Qwen/Qwen2.5-{model}-Instruct')]
runner=LocalHFRunner(weights,8,'bfloat16')
for cap in caps:
    cfg['backends']['local_hf'].update(long_max_new_tokens=int(cap),long_dtype='bfloat16',batch_size=16)
    precompute(cfg,OutputCache(f'{model}_{shard}_{cap}.jsonl'),tasks,runner_factory=lambda _:runner)
