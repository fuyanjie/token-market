import sys,json,re
from pathlib import Path
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from tasks import tasks
weights,name=sys.argv[1:]
torch.set_num_threads(6)
tok=AutoTokenizer.from_pretrained(weights,padding_side="left")
model=AutoModelForCausalLM.from_pretrained(weights,torch_dtype=torch.bfloat16).eval()
with torch.inference_mode(),open("code/"+name+".jsonl","w") as out:
    entries=list(tasks.items())
    for start in range(0,len(entries),4):
        group=entries[start:start+4]
        prompts=[tok.apply_chat_template([{"role":"user","content":"Write Python 3 code only. Implement the function described below. Use the standard library only. No input/output or examples.\n"+t[1]}],tokenize=False,add_generation_prompt=True) for _,t in group]
        enc=tok(prompts,return_tensors="pt",padding=True,add_special_tokens=False)
        gen=model.generate(**enc,max_new_tokens=512,do_sample=False,pad_token_id=tok.pad_token_id)
        for (key,_),seq in zip(group,gen):
            ans=tok.decode(seq[enc.input_ids.shape[1]:],skip_special_tokens=True)
            out.write(json.dumps(dict(id=key,text=ans,tokens=len(seq[enc.input_ids.shape[1]:].tolist())-seq[enc.input_ids.shape[1]:].tolist().count(tok.pad_token_id)))+"\n")
        out.flush()
