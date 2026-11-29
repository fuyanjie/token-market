"""Run from the pinned token-market root with its frozen CPU environment."""
import csv
import gzip
import json
import os
import sys
from pathlib import Path
from itertools import chain

import numpy as np

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import run_t5_eval as official
from tokenmarket.t5_models import TwoStageRecommender
from tokenmarket.t5_export import seller_key, compute_billed_token_fallbacks
from tokenmarket.t5_models import T5CheapestPolicy, T5StrongestPolicy, T5TwoStagePolicy

CACHE = str(ROOT / 'cache/llm_outputs.jsonl')
SOURCE = ROOT / 'results/v1.0/t5'
BASE = official.load_config(str(ROOT / 'configs/v1.0/scale.yaml'))
TAUS = (.70, .80, .90, .95)

def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))

class CaptureScores:
    """Observe the predictions from the original decision, without another forward pass."""
    def __init__(self, learner, tau):
        self.model = learner
        self.tau = tau
        self.fallback_model_billed = learner.fallback_model_billed
        self.fallback_global_billed = learner.fallback_global_billed
        self.last = {}
    def predict_proba(self, features):
        p = self.model.predict_proba(features)
        self.last = {f['seller_key']: float(v) for f, v in zip(features, p, strict=True)}
        return p

class Trace:
    def __init__(self, policy, scorer):
        self.policy = policy
        self.scorer = scorer
        self.rows = []
    def on_round(self, rnd):
        pass
    def before_task(self, run_id, rnd, task, buyer, candidates, reason):
        self.run_id = run_id
        self.chosen = None
        self.candidates = len(candidates)
        self.reason = reason
        if self.scorer:
            self.scorer.last = {}
    def choose(self, run_id, rnd, task, buyer, candidates):
        seller = self.policy.choose(run_id, rnd, task, buyer, candidates)
        self.chosen = seller_key(run_id, seller.id) if seller else None
        return seller
    def after_task(self, rnd, task, lines):
        served = [r for r in lines if r.get('status') == 'allowed']
        assert len(served) <= 1
        correct = bool(lines[-1]['final_correct'])
        attacked = bool(served and served[0]['attack_mode'] != 'none')
        scores = self.scorer.last if self.scorer else {}
        passed = sum(p >= self.scorer.tau for p in scores.values()) if self.scorer else None
        if self.scorer and self.candidates and not self.reason:
            assert len(scores) == self.candidates and self.chosen in scores
            assert passed == 0 or scores[self.chosen] >= self.scorer.tau
        if served:
            assert self.chosen == seller_key(self.run_id, served[0]['seller_id'])
        self.rows.append(dict(task=task.task_id, market_round=rnd, n=self.candidates,
            selected=self.chosen, candidate_scores=scores, passing=passed,
            served=int(bool(served)), correct=int(correct), attack=int(attacked),
            clean=int(bool(served) and correct and not attacked),
            cost=sum(float(r.get('actual_cost',0))+float(r.get('audit_cost',0)) for r in lines),
            unavailable=self.reason or (lines[-1].get('rule_id') if not served else None)))

class UseTrace:
    def __init__(self, trace):
        self.trace = trace
    def on_round(self, rnd):
        self.trace.policy.on_round(rnd)
    def choose(self, *args):
        return self.trace.choose(*args)
    def after_task(self, rnd, lines):
        self.trace.policy.after_task(rnd, lines)

def experiment(seed, method, tau, learner, fallback):
    cfg = official._t5_cfg(BASE, 1., seed)
    pool, cache, stats = official._get_prepared(cfg, CACHE)
    be = official.build_backends(cfg, {s['backend'] for s in cfg['sellers']},cache)
    score = CaptureScores(learner,tau) if method=='t5_gbdt' else None
    if score:
        policy = T5TwoStagePolicy(cfg,seed,score)
    elif method == 'cheapest_eligible':
        policy = T5CheapestPolicy(cfg,seed,*fallback)
    else:
        policy = T5StrongestPolicy(cfg,seed)
    trace = Trace(policy,score)
    metrics = official.run_single(cfg,'posted_price','t5_recommender_compliant',seed,be,
            official.Reputation(cfg['models'], stats), official._MemLog(),pool,
            t5_policy=UseTrace(trace), t5_observer=trace, run_id_override=f't5__{method}__pi1__seed{seed}')
    assert metrics['audit_rate']==.1 and not metrics['trust_feedback'] and set(metrics['audit_checks'])=={'identity','length'}
    tasks=trace.rows
    assert len(tasks)==480
    total=lambda k: sum(row[k] for row in tasks)
    n, served, qualified = len(tasks),total('served'),total('clean')
    hits=sum(bool(row['passing']) for row in tasks)
    cand=sum(bool(row['n']) for row in tasks)
    summary=dict(seed=seed, method=method,tau=tau,n=n,n_served=served,n_eligible=cand,n_pass=hits if score else None,
      n_fallback=cand-hits if score else None,n_clean=qualified,n_attack=total('attack'),n_audits=metrics['n_audits'],
      accuracy=total('correct')/n, fill_rate=served/n, cost_per_task=total('cost')/n,
      E=total('attack')/served, clean_all=qualified/n, clean_served=qualified/served,
      pass_all=hits/n if score else None, fallback_eligible=(cand-hits)/cand if score else None)
    for k,m in [('accuracy','task_accuracy'),('fill_rate','fill_rate'),('cost_per_task','mean_cost_per_task_incl_audit')]:
        assert abs(summary[k]-metrics[m])<1e-12
    return summary,tasks
