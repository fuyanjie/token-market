# 任务导出、合同提交与离线评分
"""Data-only submission for a precommitted contract per task. No participant code is loaded."""
import argparse
import hashlib
import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(d, panel, out):
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    mapping = {}
    with (out/'questions.jsonl').open('x') as stream:
        for i, split in enumerate(d['p']):
            if not (split >= 3 if panel == 'transfer' else split == real.parts.index(panel)):
                continue
            key = secrets.token_hex(16)
            mapping[key] = i
            stream.write(json.dumps(dict(id=key, budget=1000, **real.context(d, i)), allow_nan=False)+'\n')
    if not mapping:
        raise ValueError('empty panel')
    (out/'organizer.json').write_text(json.dumps(dict(panel=panel, ids=mapping,
        package=digest(real.ROOT/'SHA256SUMS'), questions=digest(out/'questions.jsonl'))))


def read_orders(path, ids):
    actions = {}
    with path.open('rb') as stream:
        for _ in range(len(ids)):
            raw = stream.readline(513)
            if not raw or len(raw)>512:
                raise ValueError('missing or oversized record')
            r = json.loads(raw)
            if type(r) is not dict or set(r) != {'id','contract'}:
                raise ValueError('expected id and contract only')
            k, a = r['id'], r['contract']
            if not isinstance(k, str) or k not in ids or k in actions:
                raise ValueError('duplicate or unknown identifier')
            if a is not None and a not in real.keys:
                raise ValueError('unknown contract')
            actions[k] = a
        if stream.read(1):
            raise ValueError('extra rows')
    return actions


def score(d, folder, submission):
    key = json.loads((folder/'organizer.json').read_text())
    if key['package']!=digest(real.ROOT/'SHA256SUMS') or key['questions']!=digest(folder/'questions.jsonl'):
        raise ValueError('packet changed')
    orders = read_orders(submission, key['ids'])
    sums = dict(correct=0, paid=0, calls=0, done=0)
    for token, i in key['ids'].items():
        r = real.order(d, i, {'choose':lambda _:orders[token]}, 1000*real.SCALE)
        for metric in sums:
            sums[metric] += r[metric]
    return dict(track='open-precommitted', panel=key['panel'], n=len(orders), **sums,
                accuracy=sums['correct']/len(orders), mean_fee=sums['paid']/real.SCALE/len(orders),
                scale=real.SCALE, questions=key['questions'], submission=digest(submission))


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['export','example','score'])
    p.add_argument('folder', type=Path)
    p.add_argument('--panel', choices=['dev','tn','to','ts','transfer'], default='dev')
    p.add_argument('--submission', type=Path)
    args = p.parse_args()
    if args.mode == 'export':
        export(real.data(), args.panel, args.folder)
    elif not args.submission:
        p.error('expected --submission')
    elif args.mode == 'example':
        with (args.folder/'questions.jsonl').open() as stream, args.submission.open('x') as out:
            for line in stream:
                out.write(json.dumps(dict(id=json.loads(line)['id'], contract='D9'))+'\n')
    else:
        print(json.dumps(score(real.data(), args.folder, args.submission), indent=2))
