# 三种买家架构的十遍训练与记忆测量
"""CPU refit of paired ten-pass buyer experiments. Requires the fixed-service training bank."""
import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'retrain'))
import numpy as np
import core as c
from batch_groups import grouped


def schedules(domain, seed, rotation):
    b = grouped(domain, seed, [rotation], want=['K10'])
    mixed, chain = b['S2'][:80], b['K10.' + str(rotation)][:80]
    result = dict(M=np.tile(mixed, (10, 1)), C=np.tile(chain, (10, 1)),
                  T=np.vstack([np.tile(chain, (9, 1)), mixed]))
    for sequence in result.values():
        if not (np.sort(sequence.reshape(10, -1)) == np.arange(3200)).all():
            raise ValueError('exposure mismatch')
    return result


def inputs(d, probes, i, ev, sc, de):
    a = probes['base'][i]
    slot = int(probes['slot'][i])
    q = probes['read'][i]
    idx = np.r_[q, ev]
    common = np.delete(np.arange(3200), slot)
    train = a[common]
    if d['p'][np.r_[a, q]].any() or np.isin(d['wide'][train], d['wide'][np.r_[q, a[slot]]]).any():
        raise ValueError('background overlaps intervention')
    if d['d'][a[slot]] != d['d'][q[0]]:
        raise ValueError('domain mismatch')
    ix = np.r_[a, idx]
    f = np.c_[sc.design(d['x'][ix], common),
              .35 * de.standard(d['extra'][ix], common, .35).astype('f')].astype('f')
    prior = np.empty((len(ix), 30), 'f')
    fold = sc.folds(d['wide'][train], 403)
    fmt = d['fmt']
    for j in range(5):
        k, sel = train[fold != j], common[fold == j]
        prior[sel] = sc.prior(fmt[k], d['y'][k].astype('f'), fmt[a[sel]])
    rest = np.r_[slot, np.arange(3200, len(ix))]
    prior[rest] = sc.prior(fmt[train], d['y'][train].astype('f'), fmt[ix[rest]])
    return a, slot, idx, f, prior


def heads(sc, x, y, xt, prior, offset, order, seed):
    def predict(n, rank=0, residual=False):
        target = y[:, np.r_[0:n, 30:30+n]].copy(order='C')
        if residual:
            target[:, :n] -= offset
        w = sc.fit(x, target, order, seed, np.r_[np.ones(n), np.full(n, .1)], rank=rank)
        return sc.predict(xt, w)[:, :n]
    return (predict(30), predict(30, residual=True) + prior,
            predict(13), predict(13, 1.5), predict(30, 1.5))


def predictions(base, values, menu, weights):
    neural, hybrid, single, relative, many = values
    stack = base['Stack'][menu, :30].copy()
    for sl, name, pred, weight in [
        (slice(13), 'Neural', single, weights[0]),
        (slice(13), 'Relative', relative, weights[1]),
        (slice(13, 30), 'Relative', many, weights[2])]:
        stack[:, sl] += weight * (pred[:, sl] - base[name][menu, sl])
    for buyer, key, policy, n in [('Solo', 'Stack', 'Solo', 13), ('Dynamic', 'Shrink', 'Econ90', 30)]:
        ensemble = stack if n == 13 else .7 * stack + .3 * base['Format'][menu, :30]
        for arch, raw in [('Neural', neural), ('Hybrid', hybrid), ('Ensemble', ensemble)]:
            bank = np.zeros_like(base[key])
            bank[menu] = base[key][menu]
            bank[menu, :30] = raw if arch == 'Ensemble' else raw.clip(0, 1)
            yield arch, buyer, raw[:5, :n], {key: bank}, policy


def run(args):
    if not 0 <= args.start < args.stop <= 800 or not 1 <= args.seeds <= 5:
        raise ValueError('invalid range')
    c.P = args.base.resolve()
    c.T = c.P / 'tables'
    import schedules as sc
    import develop as de
    import fore, risk
    fore.P = risk.P = c.P
    fore.T = risk.T = c.T
    d = c.load()
    ev = c.ids(d['p'] >= 3)
    z = de.postbank()
    pr = c.get(c.HOME / 'interventions.npz')
    rows = [r for r in c.rows(c.T/'stack_weights.csv') if int(r['component']) == 0]
    if len(rows) != 10:
        raise ValueError('expected five pairs of stack weights')
    args.out.mkdir(parents=True, exist_ok=False)
    with (args.out/'pairs.csv').open('x', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pair','seed','schedule','arch','buyer','item','common','relative',
                         'accuracy_id','accuracy_source','accuracy_combo','accuracy_all','cost_all'])
        for j, seed in enumerate(c.seeds[:args.seeds]):
            base = de.bank(seed, ['Stack','Shrink','Format','Neural','Relative'])
            s, m = rows[2*j:2*j+2]
            if int(s['seed'])!=seed or int(m['seed'])!=seed or (s['part'], m['part']) != ('single','many') or float(m['Neural']):
                raise ValueError('incompatible stack')
            weights = float(s['Neural']), float(s['Relative']), float(m['Relative'])
            for i in range(args.start, args.stop):
                a, h, idx, f, prior = inputs(d, pr, i, ev, sc, de)
                for name, order in schedules(d['d'][a], seed, (int(pr['orient'][i])+j)%8).items():
                    background = {}
                    for inside in (False, True):
                        sel = np.arange(3200)
                        if inside:
                            sel[h] = 3200
                        tr = np.r_[a, idx[0]][sel]
                        y = np.c_[d['y'][tr], np.log1p(d['paid'][tr].sum(-1)/c.SCALE)/np.log(4097)].astype('f')
                        menu = idx if inside else idx[:5]
                        stop = 3200 + len(menu)
                        vals = heads(sc, f[sel], y, f[3200:stop], prior[3200:stop], prior[sel], order, seed)
                        for arch, buyer, raw, bank, policy in predictions(base, vals, menu, weights):
                            e = raw.astype(float) - d['y'][idx[:5], :raw.shape[1]]
                            mse = np.stack([(e**2).mean(1), e.mean(1)**2, e.var(1)])
                            diff = mse[:, 0] - mse[:, 1]
                            if not inside:
                                background[arch, buyer] = diff
                                continue
                            delta = background[arch, buyer] - diff
                            result = de.choose(d, menu, bank, z, de.linemodel(c.spec['frozen'][policy]),
                                               pre=de.accfee(d, menu))
                            hit, fee = result['y'][5:], result['fee'][5:]
                            if not np.isclose(delta[0], delta[1:].sum()) or not np.all((fee>=0)&(fee<=1000.0001)):
                                raise ValueError('decomposition or payment mismatch')
                            panels = [hit[d['p'][ev]==p].mean()*100 for p in (3,4,5)]
                            writer.writerow([i, seed, name, arch, buyer, *delta, *panels, hit.mean()*100, fee.mean()])
                stream.flush()


def summarize(files, output):
    from collections import defaultdict
    values = defaultdict(list)
    seen = set()
    for path in files:
        with path.open() as stream:
            for row in csv.DictReader(stream):
                key = tuple(row[k] for k in ('schedule','arch','buyer'))
                ident = int(row['pair']), int(row['seed']), *key
                if ident in seen:
                    raise ValueError('duplicate pair')
                seen.add(ident)
                values[key].append([float(row[k]) for k in list(row)[5:]])
    import itertools
    expected = set(itertools.product(range(800), c.seeds, 'MCT', ['Neural','Hybrid','Ensemble'], ['Solo','Dynamic']))
    if seen != expected:
        raise ValueError('full aggregation requires all 800 pairs and five seeds')
    with output.open('x', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['schedule','arch','buyer','item','common','relative','accuracy_id',
                         'accuracy_source','accuracy_combo','accuracy_all','cost_all'])
        for key in sorted(values):
            arr = np.asarray(values[key])
            if not np.isfinite(arr).all():
                raise ValueError('nonfinite metric')
            writer.writerow([*key, *arr.mean(0)])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--base', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--start', type=int, default=0)
    p.add_argument('--stop', type=int, default=1)
    p.add_argument('--seeds', type=int, default=1)
    p.add_argument('--merge', nargs='+', type=Path)
    args = p.parse_args()
    if args.merge:
        summarize(args.merge, args.out)
    elif args.base:
        run(args)
    else:
        p.error('pass --base or --merge')
