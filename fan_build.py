"""Optional local FanOutQA extension. Keep questions, deliveries and generated profiles private."""
import argparse,hashlib,json,os,gc
from pathlib import Path
from market82.dataio import save_deck
from market82.parsing import plain
from trials import service
from trials.orders import initial,follow
from trials.continue_orders import histories
from trials.bank import caps
from trials.revision import bids,attach
from trials.compile import compile_card,projection
from trials.deck import validate

MODELS=('q0','q2','q4','q9')

def fixture(m,prompt):
    # Exercises the graph using invented replies that never see reference labels.
    answer='Amber\nBlue' if 'Report:' in prompt else 'Amber | 1\nBlue | 2'
    tokens=list(answer.encode())
    return len(prompt.encode()),tokens,lambda seq:(bytes(seq).decode(),len(seq))

def local(m):
    import torch
    from transformers import AutoModelForCausalLM
    t=service.tokenizer(m)
    model=AutoModelForCausalLM.from_pretrained(service.directory(m),local_files_only=True,
        trust_remote_code=False,use_safetensors=True,dtype='auto').to('cuda').eval()
    def run(_,p):
        x=service.ids(t,p)
        if len(x)+256>32768:raise ValueError('Context exceeded')
        with torch.inference_mode():
            inputs=torch.tensor([x],device='cuda')
            ids=model.generate(inputs,attention_mask=torch.ones_like(inputs),max_new_tokens=256,
                do_sample=False,pad_token_id=t.pad_token_id)[0,len(x):].tolist()
        ends=model.generation_config.eos_token_id
        if ids and ids[-1] in (ends if isinstance(ends,list) else [ends]):ids.pop()
        return len(x),ids,lambda seq:service.visible(t,m,seq)
    return run

def fill(requests,bank,is_fixture):
    for m in MODELS:
        jobs={}
        for req in requests:
            bounds=caps(req,m)
            if bounds:jobs.setdefault(req.prompt,set()).update(bounds)
        if not jobs:continue
        run=fixture if is_fixture else local(m)
        for p,bounds in jobs.items():
            inp,seq,decode=run(m,p)
            for cap in sorted(bounds|{256},reverse=True):
                if cap!=256 and len(seq)<=cap:continue
                ids=seq[:cap]
                text,visible=decode(ids)
                bank[m,p,cap]=dict(ids=ids,inp=inp,output=text,visible=visible,out=len(ids),cap=cap,
                    origin='synthetic' if is_fixture else 'native' if cap==256 else 'prefix')
        del run,decode
        gc.collect()

def compile_fan(rows,is_fixture):
    inputs=[dict(id='local.fan.'+str(i),kind='fan',q=row['question'],question_only=True) for i,row in enumerate(rows)]
    bank={}
    fill([r for x in inputs for r in initial(x)],bank,is_fixture)
    pending=[]
    for x in inputs:
        for _,replies in histories(x,bank,('q4',)):
            pending.extend(follow(x,replies))
        direct=initial(x)[0].prompt
        for (m,p,b),record in list(bank.items()):
            if p==direct:pending.extend(req for _,_,req in bids(x,record['output']))
    fill(pending,bank,is_fixture)
    compiled=[]
    for x,row in zip(inputs,rows,strict=True):
        ref=row['answer']
        card,_=compile_card(x,ref,bank,False)
        attach(card,x,ref,bank,False)
        # No similarity retrieval. Never use a same-index feature as a training label.
        card['task']['similarity']=[0.0]*24
        validate(card,bank)
        compiled.append(projection(card))
    return compiled,len(bank)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input',type=Path)
    ap.add_argument('output',type=Path)
    choice=ap.add_mutually_exclusive_group(required=True)
    choice.add_argument('--fixture',action='store_true')
    choice.add_argument('--models',type=Path)
    args=ap.parse_args()
    if not __debug__:ap.error('Assertions are required')
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parent):ap.error('Keep profiles outside source checkout')
    if not args.fixture:
        if not all((args.models/m/'config.json').is_file() for m in MODELS):ap.error('Four authorized model folders required')
        os.environ['TM_LOCAL_MODELS']=str(args.models.resolve())
    picks=[]
    seen=set()
    for row in json.loads(args.input.read_bytes()):
        ref=row['answer']
        q=plain(row['question'])
        if q in seen or not isinstance(ref,dict) or not 2<=len(ref)<=7 or not all(type(v) in (str,int,float) for v in ref.values()): continue
        seen.add(q)
        picks.append(row)
        if len(picks)==48:break
    if len(picks)!=48:raise ValueError('Need 48 distinct mapping questions')
    args.output.mkdir(mode=0o700,parents=True)
    cards,n=compile_fan(picks,args.fixture)
    for name,subset in [('train',cards[:24]),('dev-main',cards[24:])]:
        save_deck(subset,args.output/(name+'.jsonl.gz'))
    rec=dict(models=4,mode='real-input-synthetic-replies' if args.fixture else 'real-input-qwen-local',
        sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),questions=len(cards),records=n,
        nodes=sum(len(c['nodes']) for c in cards),edges=sum(len(c['edges']) for c in cards))
    (args.output/'origin.json').write_text(json.dumps(rec,indent=2))
    print(rec)
if __name__=='__main__':
    os.umask(0o077)
    main()
