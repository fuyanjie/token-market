# 数据分区、采购路径与账单校验
"""Offline checks of the distributed benchmark arrays and derived records."""
import hashlib
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

import numpy as np
import evidence
import real
import market

ROOT = Path(__file__).resolve().parent
N = evidence.SIZES["total"]
check = evidence.check


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def provenance():
    meta = json.loads((ROOT / 'data/fixed_provenance.json').read_text(encoding='utf8'))
    ext = ROOT / 'extensions'
    files = json.loads((ext / 'input_hashes.json').read_text(encoding='utf8'))
    check(files == meta['inputs'] and len(files) == 7, 'input inventory')
    for directory, table in ((ROOT, files), (ROOT / 'data', meta['published'])):
        for name, sha in table.items():
            check(digest(directory / name) == sha, 'fixed-service input changed: '+name)
    bundle = {p.name: digest(p) for p in ext.iterdir() if p.suffix in ('.py', '.json')}
    signature = hashlib.sha256(json.dumps(bundle, sort_keys=True).encode()).hexdigest()
    check(signature == meta['distributed_signature'], 'extension signature')
    check(bundle['protocol.json'] == meta['distributed_protocol'], 'method protocol')
    menu = json.loads((ROOT / 'market.json').read_text(encoding='utf8'))
    listings = [dict(zip(menu['fields'], r)) for r in menu['rows']]
    check(len(listings) == len({(r['shop'], r['model']) for r in listings}) == 108,
          'duplicate or missing listing')
    check(Counter(Counter(r['shop'] for r in listings).values()) == {3: 36}, 'shop slots')
    check({r['model'] for r in listings} == {'M'+str(i) for i in range(1,10)}, 'models')
    check(all(Decimal(r['input']) > 0 and Decimal(r['output']) > 0 for r in listings), 'prices')
    sources = evidence.read('sources')
    check(len(sources) == len({a['来源'] for a in sources}) == 15, 'source inventory')
    check(sum(int(a['材料簇']) for a in sources) == 3600 and
          sum(int(a['题数']) for a in sources) == N, 'source totals')


def arrays(d):
    shapes = dict(p=(), x=(267,), extra=(40,), fmt=(), size=(), g=(), wide=(), d=(),
                  op=(10,), y=(30,), paid=(30,3), reserve=(30,3), post=(47,18),
                  digest=(47,), outputs=(47,), inputs=(47,))
    check(set(d) == set(shapes), 'array inventory changed')
    for k, shape in shapes.items():
        check(d[k].shape == (N,)+shape and np.isfinite(d[k]).all(), 'shape or nonfinite: '+k)
    check(set(np.unique(d['y'])) == {0,1}, 'non-binary outcome')
    check(set(np.unique(d['d'])) == set(range(8)), 'domain count')
    check(all(d[k].dtype.kind in 'iu' for k in ('p','g','wide','paid','reserve','inputs','outputs')),
          'group, billing and token records must be integers')
    with np.load(ROOT/'open/lexical.npz', allow_pickle=False) as f:
        v, idx, ptr = f['v'], f['indices'], f['ptr']
        check(tuple(f['shape']) == (N,1536) and ptr.shape == (N+1,) and ptr[0] == 0
              and (np.diff(ptr) >= 0).all() and ptr[-1] == len(v) == len(idx)
              and np.isfinite(v).all() and idx.min() >= 0 and idx.max() < 1536, 'lexical index')
    panels = {p: np.flatnonzero(d['p']==i) for i,p in enumerate(real.parts)}
    panels['transfer'] = np.flatnonzero(d['p']>=3)
    panels['total'] = np.arange(N)
    check({k:len(ix) for k,ix in panels.items()} == evidence.SIZES, 'split counts')
    check(len(np.unique(d['g'])) == 3600, 'cluster count')
    for k,ix in panels.items():
        _, counts = np.unique(d['g'][ix], return_counts=True)
        check((counts == 4).all(), 'split cluster: '+k)
    transfer = d['wide'][panels['transfer']]
    linked = np.isin(transfer, d['wide'][d['p'] < 3])
    check(len(np.unique(transfer)) == 1098 and linked.sum() == 76, 'wide links changed')
    print('PASS 14,400 tasks | 3,600 core clusters | 15 source totals | six disjoint core splits')
    print('NOTE transfer 4,400 | 1,100 core / 1,098 broad | 76 broadly linked | 4,324 after exclusion')
    return panels


def tariff():
    """Find a jointly attainable pair of lowest opening rates for each model."""
    result = {}
    check(market.cfg['rotations']==24, 'opening rotation count')
    for model in {key[1] for key in market.rows}:
        minima = set()
        for rotation in range(market.cfg['rotations']):
            quotes = [market.rates(key,market.opening(key,rotation))
                      for key in market.rows if key[1]==model]
            pair = tuple(map(min,zip(*quotes)))
            check(pair in quotes, 'unattainable pair of minimum rates: '+model)
            minima.add(pair)
        check(len(minima)==1, 'inconsistent opening minima: '+model)
        rates = tuple(value*real.SCALE for value in minima.pop())
        check(all(rate==int(rate) for rate in rates), 'tariff precision: '+model)
        result[model]=tuple(map(int,rates))
    return result


def billing(d, panels):
    grid, names = evidence.contracts()
    check(sorted(real.keys) == sorted(real.book) == names and len(real.roles)==47, 'menu inventory')
    check(len(real.spec['cap']) == 47, 'role caps')
    check(sum(len(v)==1 for v in real.book.values()) == 13, 'single-order menu')
    history, prices = {}, tariff()
    steps = 0
    for j,k in enumerate(real.keys):
        path = real.book[k]
        check(1 <= len(path) <= 3 and path[-1]==k and len(set(path))==len(path), 'workflow '+k)
        roles = [real.roles[role] for role in path]
        inp, out = d['inputs'][:,roles], d['outputs'][:,roles]
        caps = np.asarray(real.spec['cap'])[roles]
        check((inp>0).all() and (out>=0).all() and (out<=caps).all(), 'usage '+k)
        paid, hold = d['paid'][:,j,:], d['reserve'][:,j,:]
        check((paid[:,:len(path)]>0).all() and (paid<=hold).all() and
              not paid[:,len(path):].any() and not hold[:,len(path):].any(), 'billing '+k)
        for t, role in enumerate(path):
            steps += N
            a,b = prices['M'+role[-1]]
            base_fee = inp[:,t].astype(np.int64)*a
            check(np.array_equal(base_fee+out[:,t].astype(np.int64)*b,paid[:,t]),
                  'usage charge mismatch: '+role)
            check(np.array_equal(base_fee+int(caps[t])*b,hold[:,t]),
                  'output hold mismatch: '+role)
            # A parallel extractor is paid second but does not consume its sibling.
            parents = [] if k.startswith(('F','J')) and t==1 else path[:t]
            prefix, p, h = history.setdefault(role, (parents, paid[:,t], hold[:,t]))
            check(prefix==parents and np.array_equal(p, paid[:,t]) and
                  np.array_equal(h,hold[:,t]), 'inconsistent role or prefix '+role)
        for split, ix in panels.items():
            row = grid[split,k]
            counts = dict(n=len(ix), steps=len(ix)*len(path), correct=d['y'][ix,j].sum(),
                          inp=inp[ix].sum(), out=out[ix].sum(),
                          empty=(out[ix]==0).any(axis=1).sum(),
                          at_cap=(out[ix]==caps).any(axis=1).sum())
            for field, value in counts.items():
                check(int(row[field]) == value, f'{split}/{k}: {field} mismatch')
            check(int(row['correct']) <= int(row['valid']) <= len(ix), f'{split}/{k}: validity bounds')
            for field, entries in [('paid',paid),('reserve',hold)]:
                delta = Decimal(row[field])-Decimal(int(entries[ix].sum()))/real.SCALE
                check(abs(delta) <= Decimal('0.0000001'), f'{split}/{k}: {field} mismatch')
    off = set(real.roles)-history.keys()
    check(off == {'Y58','F588','G58','J588'}, 'reserved workflows')
    for role in off:
        check(all(not d[k][:,real.roles[role]].any() for k in ['inputs','outputs','post']),
              'unexpected active role '+role)
    check(steps==777600, 'billing step count')
    print('PASS 777,600 workflow steps | payments and holds repriced using all 24 opening rotations')
    print('PASS 432,000 task-contract cells | 240 aggregate rows | 43 used roles | 4 excluded')
    print('NOTE valid counts are bounds-checked. Use materials/verify.py for the distributed texts, answer keys and visible responses.')


def components(groups):
    # Each intervention joins its materials. Count connected blocks, not replacements.
    parent = {}
    def find(x):
        parent.setdefault(x,x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for block in groups:
        for item in block[1:]:
            parent[find(item)] = find(block[0])
    return len({find(a) for a in parent})


def probes(d):
    with np.load(ROOT/'open/interventions.npz', allow_pickle=False) as f:
        base, slot, read = f['base'], f['slot'], f['read']
        check(base.shape == (800,3200) and slot.shape == (800,) and read.shape == (800,5),
              'probe layout')
        check(base.min()>=0 and base.max()<N and read.min()>=0 and read.max()<N
              and slot.min()>=0 and slot.max()<3200, 'probe indices')
        check(not d['p'][base].any() and not d['p'][read].any(), 'non-fitting probe')
        check((np.diff(np.sort(base,axis=1),axis=1)>0).all(), 'duplicate training position')
        h = base[np.arange(800),slot]
        group = np.column_stack((read,h))
        check((d['d'][h]==d['d'][read[:,0]]).all(), 'replacement domain')
        for i,row in enumerate(group):
            others = np.delete(base[i],slot[i])
            check(len(np.unique(d['g'][row]))==4 and
                  not np.isin(d['wide'][others],d['wide'][row]).any(), 'probe overlap '+str(i))
        check(components(d['g'][group])==400 and components(d['wide'][group])==364,
              'probe dependency blocks')
    with np.load(ROOT/'open/paired.npz', allow_pickle=False) as f:
        for k, tail in [('accuracy',()),('loss',(5,)),('hash60',())]:
            x = f[k]
            check(x.shape == (5,800,4,3)+tail and np.isfinite(x).all(), 'paired archive '+k)
    print('PASS 800 interventions | 400 core / 364 broad blocks | 48,000 archived fits (eight passes)')


def run():
    provenance()
    print('PASS published hashes | 36 shops | 108 listings | 9 model slots')
    d = real.data()
    panels = arrays(d)
    billing(d,panels)
    probes(d)
    print('PASS offline consistency only. This check does not certify semantic correctness or blindness.')
