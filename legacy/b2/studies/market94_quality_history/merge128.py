from fee_quote import ROOT,prepare_panel
from tokenmarket.backends import render_task_prompt,prompt_sha256
import json
pool={t.task_id:t for t in prepare_panel()[1] if t.difficulty==3}
rows=[]
for m in ('1.5','3','7'):
 seen=set()
 for file in sorted((ROOT/'raw128').glob(m+'_*.jsonl')):
  for r in map(json.loads,open(file)):
   t=pool[r['pool_task_id']]
   assert t.task_id not in seen and r['gold']==t.gold and r['prompt_sha256']==prompt_sha256(render_task_prompt(t))
   assert r['max_new_tokens']==128 and 0<r['reasoning_tokens']<=128 and r['dtype']=='float32'
   assert r['model_name'].endswith('/1.5' if m=='1.5' else '/Qwen-'+m+'B')
   seen.add(t.task_id)
   r['model_name']='Qwen/Qwen2.5-'+m+'B-Instruct'
   rows.append(r)
 assert seen==set(pool)
(ROOT/'cache/short_hard128.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
