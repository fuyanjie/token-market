# 买家得分、费用与基线对照
"""Compare a trusted local fixed-service run with the published reference means.

By default, check recorded receipts without executing buyer code. Providing
--buyer explicitly requests a deterministic replay of the trusted original file. The original log doesn't identify which final answer was retained,
so flag every row where the two legal choices have different scores.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import re

import numpy as np
import evidence
import real

check = evidence.check


def verify_config(s):
    check(s.get('track') == 'fixed' and s.get('panel') == 'transfer' and
          type(s.get('budget')) is int and s['budget'] == 1000,
          'comparison requires real --panel transfer --budget 1000')
    check(type(s.get('seed')) is int and re.fullmatch(r'[0-9a-f]{64}',s['buyer']),
          'invalid order seed or buyer file hash')
    check(set(s['splits'])=={'tn','ts','to'},'missing or extra panel')


def verify_order(d, i, r, cash):
    """Return the set of scores possible under legal retention choices."""
    check(r['panel']==real.parts[d['p'][i]],'wrong task order or panel')
    check(all(type(r[k]) is int for k in ('calls','paid','remaining','correct','done','rejected'))
          and isinstance(r['receipts'],list), 'invalid bill types')
    check(r['remaining'] >= 0 and r['paid']+r['remaining']==cash,
          'payment plus final balance must equal the initial budget')
    initial, final = r['initial'], r['contract']
    check((initial is None or initial in real.keys) and
          (final is None or final in real.keys), 'unknown contract')
    # The recorded plan can name a workflow that stopped after its first direct call.
    def after(_):
        if len(r['receipts'])==1 and initial==final:
            return None
        return final

    plan = dict(choose=lambda _: initial, after=after)
    replay = real.order(d,i,plan,cash)
    check(set(r)==set(replay)|{'panel','remaining'}, 'unexpected order fields')
    for k in replay:
        if k!='correct':
            check(r[k]==replay[k],'replay mismatch: '+k)
    possible = {replay['correct']}
    if r['calls']>1 and r['receipts'][0]['role'] in real.keys[:13]:
        possible.add(real.order(d,i,dict(plan,keep=lambda _: True),cash)['correct'])
    check(r['correct'] in possible, 'unreachable score')
    return possible


def totals(rows):
    n=len(rows)
    hits=sum(r['correct'] for r in rows)
    return dict(n=n,accuracy=hits/n,mean_fee=sum(r['paid'] for r in rows)/real.SCALE/n,
                calls=sum(r['calls'] for r in rows),complete=sum(r['done'] for r in rows),
                rejected=sum(r['rejected'] for r in rows),score40=40*hits/n)


def verify_totals(rows, expected):
    stats = totals(rows)
    for k,v in stats.items():
        check(type(expected[k]) in (int,float) and math.isclose(expected[k],v,abs_tol=1e-10,rel_tol=1e-12),
              'score mismatch: '+k)
    return stats


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay_buyer(path, info, data, indices, rows, ambiguous):
    """Optional deterministic replay. Never run code from a ledger or a bundle."""
    check(sha(path)==info['buyer'], 'buyer file hash differs from the original run')
    api=real.load(path,data)
    original_keep=api.get('keep')
    decisions=[]
    def logged_keep(receipts):
        decision=bool(original_keep(receipts))
        choices.append(decision)
        return decision
    if original_keep is not None:
        api['keep']=logged_keep
    for pos,(i,row) in enumerate(zip(indices,rows),1):
        choices=[]
        rerun=real.order(data,i,api,info['budget']*real.SCALE)
        check(all(row[k]==v for k,v in rerun.items()), f'trusted buyer replay diverged at order {pos}')
        receipts=row['receipts']
        if not receipts or receipts[0]['role'] not in real.keys[:13] or len(receipts)<2:
            continue
        if receipts[-1]['role']!=row['contract']:
            continue  # No second terminal answer was purchased.
        check(len(choices)==int(original_keep is not None), 'retention callback count')
        keep=bool(choices and choices[0])
        chosen=receipts[0]['role'] if keep else row['contract']
        check(int(data['y'][i,real.keys.index(chosen)])==row['correct'], 'retained score')
        decisions.append(dict(position=pos,first=receipts[0]['role'],last=row['contract'],
                              adopted=chosen,kept_first=int(keep),scores_differ=int(pos in ambiguous)))
    check(sum(r['scores_differ'] for r in decisions)==len(ambiguous), 'incomplete retention replay')
    return decisions


def run(run_dir, out, buyer=None):
    score, ledger = run_dir/'score.json', run_dir/'orders.jsonl'
    info=json.loads(score.read_text(encoding='utf8'))
    verify_config(info)
    d=real.data()
    indices=np.flatnonzero(d['p']>=3).tolist()
    random.Random(info['seed']).shuffle(indices)
    check(len(indices)==evidence.SIZES['transfer'], 'panel size')
    rows, ambiguous = [],set()
    with ledger.open(encoding='utf8') as stream:
        for pos,line in enumerate(stream):
            check(pos<len(indices),'extra orders')
            try:
                r=json.loads(line)
                possible=verify_order(d,indices[pos],r,info['budget']*real.SCALE)
            except (ValueError,TypeError,KeyError,IndexError) as exc:
                raise ValueError(f'order {pos+1}: {exc}') from exc
            if len(possible)>1:
                ambiguous.add(pos+1)
            rows.append(r)
    check(len(rows)==len(indices),'incomplete run')
    stats=verify_totals(rows,info['overall'])
    for panel in ('tn','ts','to'):
        sub=[r for r in rows if r['panel']==panel]
        check(len(sub)==evidence.SIZES[panel], 'invalid split: '+panel)
        verify_totals(sub,info['splits'][panel])
    decisions = [] if buyer is None else replay_buyer(buyer,info,d,indices,rows,ambiguous)
    refs,_=evidence.reproduce()
    contrasts=[dict(method=r['method'],reference_accuracy=r['score'],
                    reference_mean_fee=r['fee'],reference_calls_per_task=r['calls'],
                    reference_submission=r['done'],
                    run_minus_reference_pp=100*(stats['accuracy']-r['score']),
                    run_minus_reference_fee=stats['mean_fee']-r['fee'],
                    run_minus_reference_calls=stats['calls']/stats['n']-r['calls'],
                    run_minus_reference_submission_pp=100*(stats['complete']/stats['n']-r['done']))
               for r in refs]
    result=dict(track=info['track'],panel=info['panel'],budget=info['budget'],
                order_seed=info['seed'],buyer_sha256=info['buyer'],overall=stats,
                split_scores=info['splits'],ambiguous_retention_scores=len(ambiguous),
                buyer_replay_matched=buyer is not None,retention_opportunities_replayed=len(decisions),
                unresolved_score_choices=len(ambiguous) if buyer is None else 0,
                score_sha256=sha(score),orders_sha256=sha(ledger),
                benchmark_manifest_sha256=sha(Path(__file__).resolve().parent/'SHA256SUMS'),
                interpretation='Descriptive differences. One run vs five-seed means. '
                'Ledger consistency does not certify information use or answer retention.')
    out.mkdir(parents=True,exist_ok=False)
    if buyer is not None:
        with (out/'retention.csv').open('x',encoding='utf8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=['position','first','last','adopted','kept_first','scores_differ'],
                             lineterminator='\n')
            w.writeheader()
            w.writerows(decisions)
        print('Trusted policy replay matched | retention opportunities:',len(decisions))
    with (out/'comparison.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(contrasts[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(contrasts)
    (out/'summary.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf8')
    print('Checked',len(rows),'bills | ambiguous scores in original ledger:',len(ambiguous))
    print('Descriptive only | run minus 15 published means |',out/'comparison.csv')
