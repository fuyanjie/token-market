from pathlib import Path
import json
from tokenmarket.backends import parse_answer
import sys
p=Path(sys.argv[1])
tasks=[json.loads(l) for l in (p/'tasks.jsonl').open()]
for m in ('3B','7B'):
 lines=[]
 for cap in (256,512,1024):
  for shard in range(3):
   data=(p/f'{m}_{shard}_{cap}.jsonl').read_text().splitlines()
   rows=list(map(json.loads,data))
   assert len(rows)==16 and {r['pool_task_id'] for r in rows}=={r['id'] for r in tasks[16*shard:16*shard+16]}
   for r in rows:
    assert r['max_new_tokens']==cap and r['model_name']==f'Qwen/Qwen2.5-{m}-Instruct' and r['dtype']=='bfloat16' and r['batch_size']==16
    assert 0<r['reasoning_tokens']<=cap and r['raw_text'] and r['correct']==(parse_answer(r['raw_text'])[0]==r['gold'])
   lines.extend(data)
 (p/(m+'.jsonl')).write_text('\n'.join(lines)+'\n')
