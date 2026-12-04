"""Generate a matched greedy control and two honest sampled answers per short prompt, on CPU."""
import argparse
import json
from pathlib import Path

import torch
from tokenmarket.backends import LocalHFRunner, parse_answer, render_task_prompt
from tokenmarket.config import load_config
from tokenmarket.tasks import build_synthetic_pool


def main():
    p = argparse.ArgumentParser()
    p.add_argument("weights", type=Path)
    p.add_argument("config", type=Path)
    p.add_argument("batch", type=int, choices=range(5))
    p.add_argument("out", type=Path)
    p.add_argument("--threads", type=int, default=4)
    args = p.parse_args()
    pool = sorted(build_synthetic_pool(load_config(str(args.config))),
                  key=lambda t: (t.difficulty, len(t.question), t.task_id))
    tasks = pool[args.batch*16:(args.batch+1)*16]
    runner = LocalHFRunner(str(args.weights), args.threads, "float32").load()
    tok = runner._tok
    model = runner._model
    prompts = [tok.apply_chat_template([{"role":"user","content":render_task_prompt(t)}],
                                       tokenize=False, add_generation_prompt=True) for t in tasks]
    enc = tok(prompts, padding=True, return_tensors="pt")
    with args.out.open("w") as f, torch.inference_mode():
        for draw in ("greedy", "sample1", "sample2"):
            seed = 42000 + 100*args.batch + ("greedy","sample1","sample2").index(draw)
            torch.manual_seed(seed)
            sample = draw != "greedy"
            outputs = model.generate(**enc, max_new_tokens=256, do_sample=sample, temperature=.7 if sample else None,
                                     top_p=.9 if sample else None, top_k=0 if sample else None, pad_token_id=tok.pad_token_id)
            for t,row in zip(tasks,outputs[:,enc["input_ids"].shape[1]:]):
                text = tok.decode(row,skip_special_tokens=True)
                f.write(json.dumps(dict(size=args.weights.name, task=t.task_id, draw=draw, seed=seed,
                                        answer=parse_answer(text)[0], text=text))+"\n")
            f.flush()


if __name__ == "__main__":
    main()
