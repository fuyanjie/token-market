"""Read only the question/options for inference; score the four possible next-token labels."""
import argparse
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

p=argparse.ArgumentParser()
p.add_argument("weights");p.add_argument("out");p.add_argument("--threads",type=int,default=6)
args=p.parse_args()
torch.set_num_threads(args.threads)
tok=AutoTokenizer.from_pretrained(args.weights, padding_side="left")
model=AutoModelForCausalLM.from_pretrained(args.weights,torch_dtype=torch.bfloat16).eval()
if not tok.pad_token:tok.pad_token=tok.eos_token
letters=[tok.encode(a,add_special_tokens=False) for a in "ABCD"]
assert all(len(a)==1 for a in letters)
items=[]
for line in Path("items.jsonl").read_text().splitlines():
    r=json.loads(line)
    prompt=r["question"]+"\n"+"\n".join(f"{a}. {o}" for a,o in zip("ABCD",r["choices"]))+"\nAnswer with one letter: A, B, C, or D."
    ids=tok.apply_chat_template([dict(role="user",content=prompt)],add_generation_prompt=True,tokenize=True)
    items.append((r["id"],ids))
items.sort(key=lambda x:len(x[1]))
with torch.inference_mode(),open(args.out,"w") as f:
    for i in range(0,len(items),8):
        batch=items[i:i+8]
        enc=tok.pad([dict(input_ids=ids) for _,ids in batch],return_tensors="pt")
        logits=model(**enc,use_cache=False,logits_to_keep=1).logits[:,-1,[a[0] for a in letters]].float()
        for (ident,ids),scores in zip(batch,logits.tolist()):
            f.write(json.dumps(dict(id=ident,pred=max(range(4),key=scores.__getitem__),input_tokens=len(ids),scores=scores))+"\n")
        f.flush()
