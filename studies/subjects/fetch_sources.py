from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import json,sys
p=Path(sys.argv[1]); p.mkdir(parents=True,exist_ok=True)
def fetch(k):
 ds='ehovy/race' if k in ('middle','high') else 'cais/mmlu'
 rows=[]
 for offset in (range(0,300,100) if ds=='ehovy/race' else [0]):
  u='https://datasets-server.huggingface.co/rows?'+urlencode(dict(dataset=ds,config=k,split='test',offset=offset,length=100))
  for attempt in range(4):
   try:
    with urlopen(u,timeout=30) as f: rows.extend(json.load(f)['rows'])
    break
   except Exception:
    if attempt==3:raise
 (p/(k+'.json')).write_text(json.dumps(dict(rows=rows)))
 print(k,len(rows),flush=True)
with ThreadPoolExecutor(6) as pool:list(pool.map(fetch,'elementary_mathematics high_school_mathematics college_mathematics conceptual_physics high_school_physics college_physics high_school_computer_science college_computer_science high_school_world_history middle high'.split()))

with urlopen("https://raw.githubusercontent.com/czyssrs/FinQA/main/dataset/test.json",timeout=120) as f:
    (p/"fin.json").write_bytes(f.read())
