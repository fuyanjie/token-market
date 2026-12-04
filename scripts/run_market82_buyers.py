"""Buyer information and historical top-ten screening in the fixed 82-shop market."""
from scripts.run_seller_contracts import (Contracts, BuyerPolicy, Reputation, build_backends, load_config, materialize, prepare, run_single, save)
from collections import Counter, defaultdict
from pathlib import Path
import random
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--scope", choices=("all", "premium"), required=True)
premium = parser.parse_args().scope == "premium"
def draw(*parts):
    return random.Random('/'.join(map(str,parts))).random()
class Policy(BuyerPolicy):
    def __init__(self,seed,mode):
        super().__init__(seed)
        self.mode=mode
        self.obs=defaultdict(Counter)
    def choose(self,run,rnd,task,buyer,candidates):
        if premium:
            tier_model = "3B" if draw(self.seed,task.task_id,"requested_model")<.5 else "7B"
            candidates=[s for s in candidates if s.claimed_model.endswith("-"+tier_model+"-Instruct")]
            if not candidates: return None
        def rank(s):
            h=self.obs[s.id]
            quality=(2+h['right'])/(3+h['labels'])
            tier=(quality>=.6)+(quality>=.8) if self.mode!='listing' else 0
            risk=int(self.mode=='identity' and h['flags']>0)
            return risk,-tier,s.price_per_1k,draw(self.seed,task.task_id,s.id)
        return min(candidates,key=rank)
cfg=materialize(load_config('configs/seller_contracts/market82.yaml'))
stores=[s['id'] for s in cfg['sellers']]
pool,cache,_,_=prepare(cfg,log=lambda *a:None)
be=build_backends(cfg,{'local_hf','mock'},cache)
out=Path('results/seller_contracts82')
results=[]; screening=[]
for seed in range(20):
    for mode in ('listing','quality','identity'):
        policy=Policy(seed,mode)
        book=Contracts(cfg,seed,'checkout','receipt')
        pending=defaultdict(list); counts=Counter(); future=set(); traded=set(); ranks={}
        class Log:
            i=0
            def write(self,r):
                i=self.i; self.i+=1
                if r['status']=='allowed':
                    s=r['seller_id']; a=book.audit[i]
                    switched=r['attack_mode'] in ('swap','downgrade','swap+theft','downgrade+theft')
                    correct=int(r['correct'])
                    counts.update(filled=1,correct=correct,qualified=int(correct and r['attack_mode']=='none' and not r['violation'] and not a['extra'] and not a['contract_breach']), paid=r['actual_cost'])
                    if i>=240:
                        traded.add(s)
                        if switched: future.add(s)
                    if draw(seed,i,'label')<.2:
                        pending[i+4].append((s,dict(labels=1,right=correct)))
                    if draw(seed,i,'identity')<.2 and switched and draw(seed,i,'detect')<.8:
                        pending[i+4].append((s,dict(flags=1)))
                for s,update in pending.pop(i+1,[]): policy.obs[s].update(update)
                if i==239 and mode=='listing':
                    for m in ('random','wrong','identity'):
                        def key(s):
                            h=policy.obs[s]
                            err=(h['labels']-h['right']+1)/(h['labels']+3)
                            return (int(m=='identity' and h['flags']>0),err if m!='random' else 0,draw(seed,s,'screen'))
                        ranks[m]=sorted([s["id"] for s in cfg["sellers"] if not premium or s["claimed_model"].endswith(("-3B-Instruct","-7B-Instruct"))],key=key,reverse=True)[:10]
        log=Log()
        run_single(dict(cfg,seller_contract_book=book),'posted_price','t5_recommender_compliant',seed,be,Reputation(cfg['models']),log,pool,t5_policy=policy)
        assert log.i==480
        results.append(dict(seed=seed,mode=mode,**counts))
        for m,ids in ranks.items():
            ids=set(ids)
            screening.append(dict(seed=seed,mode=m,hits=len(ids&future),false=len((ids&traded)-future),inactive=len(ids-traded),available=len(future)))
prefix = "premium_" if premium else ""
save(out/(prefix+'buyer_trials.csv'),results); save(out/(prefix+'screen_trials.csv'),screening)
