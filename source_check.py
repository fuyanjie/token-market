# 授权材料与服务回执的一致性核验
"""Cross-check licensed local extracts against open task usage and grades. No network access."""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real


def check(stream, d, sources):
    seen = set()
    materials = {}
    roles = {}
    for line in stream:
        r = json.loads(line)
        i, k = r['row'], r['contract']
        if type(i) is not int or not 0<=i<len(d['p']) or k not in real.keys or (i,k) in seen:
            raise ValueError('invalid task or repeated contract')
        src = r['source']
        if src not in sources or r['snapshot'] != sources[src]:
            raise ValueError('source fingerprint mismatch')
        material = r['material_sha256']
        if len(material)!=64 or any(c not in '0123456789abcdef' for c in material):
            raise ValueError('expected lowercase SHA-256')
        if materials.setdefault(int(d['g'][i]), (src, material)) != (src, material):
            raise ValueError('inconsistent material assignment')
        if r['panel'] != real.parts[d['p'][i]] or type(r['grade']) is not int or r['grade'] != d['y'][i,real.keys.index(k)]:
            raise ValueError('partition or grade mismatch')
        if len(r['steps']) != len(real.book[k]):
            raise ValueError('missing steps')
        parents = []
        for j,(role, receipt) in enumerate(zip(real.book[k], r['steps'])):
            a = real.roles[role]
            # Independent resampling and parallel evidence steps only meet at fusion.
            expected = [] if k.startswith(('F','J','K')) and j==1 else parents
            if receipt['role']!=role or receipt['parents']!=expected:
                raise ValueError('incorrect predecessor')
            for field in ['inputs','outputs']:
                if type(receipt[field]) is not int or receipt[field]!=d[field][i,a]:
                    raise ValueError('usage mismatch')
            h = hashlib.sha256(receipt['response'].encode('utf-8')).hexdigest()
            if roles.setdefault((i,role),h)!=h:
                raise ValueError('inconsistent response')
            parents.append(h)
        seen.add((i,k))
    if not seen:
        raise ValueError('empty extract')
    return dict(contracts=len(seen), tasks=len({i for i,k in seen}), clusters=len(materials),
                roles=len(roles), total=len(d['p'])*len(real.keys))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('extract', type=Path)
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    with (real.ROOT/'data/sources.csv').open(encoding='utf-8-sig') as f:
        sources = {r['来源']:r['来源指纹'] for r in csv.DictReader(f)}
    with args.extract.open(encoding='utf-8') as f:
        result = check(f, real.data(), sources)
    if args.full and result['contracts']!=result['total']:
        raise ValueError('partial extract')
    print(json.dumps(result))
