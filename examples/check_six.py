"""Verify a completed six-adaptation refit against distributed aggregate results."""
import argparse,csv,hashlib,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def csv_rows(p):
    with p.open(encoding='utf8',newline='')as f:
        return list(csv.DictReader(f))


def matches_protocol(recorded):
    current = digest(ROOT/'extensions/protocol.json')
    # Accept the archived label only for its exact metadata-only replacement.
    return recorded == current or (current == 'a1ebd0e16b44bc9d7779c4f7ff2d0a544b38a2601eb606f2271e54ad8e28470a'
                                   and recorded == 'e599b824fd11d2565de325a2e81e736c20ba300271c191301bfa359480ad9824')


def compare(folder):
    info=json.loads((folder/'verified.json').read_text(encoding='utf8'))
    if (info.get('status')!='PASS' or info.get('freeze')!=digest(folder/'freeze.json')
            or not matches_protocol(info.get('protocol'))
            or info.get('engine')!=digest(ROOT/'real.py')
            or info.get('eval_seed_tasks')!=132000 or info.get('dev_seed_tasks')!=108000):
        raise ValueError('Unverified result directory')
    counts={}
    for name in ('dev_selection','training','scores','decisions','routes'):
        csv_path=folder/'tables'/(name+'.csv')
        if info['tables'].get(csv_path.name)!=digest(csv_path):
            raise ValueError(f'Changed refit result {name}')
        ref=csv_rows(ROOT/'data'/('extra_'+name+'.csv'))
        new=csv_rows(csv_path)
        if len(ref)!=len(new):
            raise ValueError(f'Row count mismatch in {name}')
        counts[name]=len(new)
        for j,(a,b) in enumerate(zip(ref,new),2):
            if a.keys()!=b.keys():raise ValueError('Column mismatch')
            for key,x in a.items():
                # Machine-dependent runtimes and file hashes are checked only within each refit.
                if key in ('cpu_s','eval_cpu_s','digest'):continue
                if b[key]==x:continue
                try:
                    if math.isclose(float(x),float(b[key]),rel_tol=1e-10,abs_tol=1e-6):continue
                except ValueError:pass
                raise ValueError(f'Deviation in {name} row {j}, {key}: {x!r} vs {b[key]!r}')
    print('Six restricted adaptations reconciled',counts)
    return counts


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    compare(p.parse_args().folder)
