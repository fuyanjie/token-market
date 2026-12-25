"""Two independent HTTP inference workers. Synthetic benchmark questions only."""
import argparse
import csv
import json
import os
import random
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tokenmarket.backends import LocalHFRunner, parse_answer, render_task_prompt
from tokenmarket.config import load_config
from tokenmarket.tasks import build_task_pool

def append(file, value):
    with file.open("a") as f:
        f.write(json.dumps(value)+"\n")

def serve(node, folder, weights):
    runner=LocalHFRunner(weights, 6, "float32").load()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            rows=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            replies={}
            work=[]
            for r in rows:
                if node=="primary" and r["outage"]:
                    replies[r["id"]]={"status":503}
                    append(folder/(node+".log"), dict(id=r["id"],event="unavailable"))
                    continue
                work.append(r)
            for i in range(0,len(work),16):
                batch=work[i:i+16]
                out,_=runner.generate([r["prompt"] for r in batch],256)
                for r,(raw,n) in zip(batch,out):
                    if r["plan"]=="reuse":
                        append(folder/"secondary_corpus.jsonl",dict(id=r["id"],prompt=r["prompt"]))
                    append(folder/(node+".log"),dict(id=r["id"],event="inference",pid=os.getpid(),node=node,tokens=n,answer=raw))
                    replies[r["id"]]={"status":200,"answer":parse_answer(raw)[0],"tokens":n}
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps(replies).encode())
    server=HTTPServer(("127.0.0.1",0),Handler)
    (folder/(node+".port")).write_text(str(server.server_port))
    server.serve_forever()

def run(folder, weights, config, priced):
    folder.mkdir(parents=True,exist_ok=False)
    processes=[]
    try:
        offset = 16 if priced else 0
        for j,node in enumerate(("primary","backup")):
            processes.append(subprocess.Popen(["taskset","-c",f"{32+offset+8*j}-{37+offset+8*j}",sys.executable,__file__,"--node",node,
                                              "--out",str(folder),"--weights",weights]))
        while not all((folder/(n+".port")).exists() for n in ("primary","backup")):
            if any(p.poll() is not None for p in processes): raise RuntimeError("worker exited")
            time.sleep(1)
        def call(node,rows):
            if not rows:return {}
            req=urllib.request.Request("http://127.0.0.1:"+ (folder/(node+".port")).read_text(),data=json.dumps(rows).encode())
            with urllib.request.urlopen(req,timeout=900) as response:return json.load(response)
        rng=random.Random(1204)
        pool=build_task_pool(load_config(config))
        tasks=[]
        for kind in sorted({t.task_type for t in pool}):
            tasks+=rng.sample([t for t in pool if t.task_type==kind],8)
        rng.shuffle(tasks)
        strict=set(rng.sample(range(32),16))
        faults=set(rng.sample(sorted(strict),4)+rng.sample(sorted(set(range(32))-strict),4))
        orders=[]
        arms = [("NZ","plain"),("NZ","terms"),("NZ","all_private")]
        if not priced:
            arms.extend([("CA","country"),("CA","province"),("CA","no_outage")])
        for case,arm in arms:
            rows=[]
            for i,t in enumerate(tasks):
                plan="reuse" if case=="NZ" and (arm=="plain" or arm=="terms" and i not in strict) else "private"
                rows.append(dict(id=f"{case}-{arm}-{i}",prompt=render_task_prompt(t),plan=plan,
                                 outage=case=="CA" and arm!="no_outage" and i in faults))
            credit = 32.
            admitted = []
            prices = {}
            for r in rows:
                price = 1.25 if priced and r["plan"]=="private" else 1.
                if credit>=price:
                    admitted.append(r)
                    prices[r["id"]]=price
                    credit-=price
            replies={r["id"]:{"status":402} for r in rows}
            replies.update(call("primary",admitted))
            retry=[r for i,r in enumerate(rows) if replies[r["id"]]["status"]==503 and (arm!="province" or i not in strict)]
            replies.update(call("backup",retry))
            for i,(t,r) in enumerate(zip(tasks,rows)):
                rep=replies[r["id"]]
                orders.append(dict(case=case,arm=arm,id=r["id"],task=t.task_id,restricted=int(i in strict),
                                   filled=int(rep["status"]==200),correct=int(rep.get("answer")==t.gold),
                                   tokens=rep.get("tokens",0), paid=prices.get(r["id"],0) if rep["status"]==200 else 0))
            print(case,arm,"completed",flush=True)
        logs={x["id"]:node for node in ("primary","backup") for x in map(json.loads,((folder/(node+".log")).read_text().splitlines() if (folder/(node+".log")).exists() else [])) if x["event"]=="inference"}
        corpus=list(map(json.loads,(folder/"secondary_corpus.jsonl").read_text().splitlines()))
        reused={r["id"] for r in corpus}
        (folder/"secondary_word_counts.json").write_text(json.dumps(Counter(word for r in corpus for word in r["prompt"].lower().split())))
        assert len(logs)==sum(r["filled"] for r in orders)
        totals={}
        for r in orders:
            rid=r["id"]; r["executed"]=logs.get(rid,""); r["in_secondary_corpus"]=int(rid in reused)
            bad=r["restricted"] and (rid in reused if r["case"]=="NZ" else r["executed"]=="backup")
            r.update(mismatch=int(bad),false_credit=r["correct"]*int(bad),qualified=r["correct"]*int(not bad))
            m=totals.setdefault(r["arm"],Counter()); m.update({k:r[k] for k in ("filled","correct","mismatch","false_credit","qualified","tokens","in_secondary_corpus","paid")})
        with (folder/"orders.csv").open("w") as f:
            w=csv.DictWriter(f,orders[0]); w.writeheader(); w.writerows(orders)
        (folder/"summary.json").write_text(json.dumps(totals,indent=2))
        print(totals)
    finally:
        for p in processes:p.terminate()
        for p in processes:p.wait()

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--out",type=Path,required=True); ap.add_argument("--weights",required=True)
    ap.add_argument("--priced",action="store_true"); ap.add_argument("--config"); ap.add_argument("--node")
    a=ap.parse_args()
    if a.node:serve(a.node,a.out,a.weights)
    else:run(a.out,a.weights,a.config,a.priced)
