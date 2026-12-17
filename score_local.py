"""Operator process for reviewed local programs only. No security sandbox. Use judge on Linux for isolation."""
import argparse,hashlib,json,os
from pathlib import Path
from market82.arena import settings,contest
from market82.client import External
from market82.dataio import panel

def main():
    if not __debug__: raise SystemExit('Do not run the evaluator with -O')
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    settings(p)
    p.add_argument('folder',type=Path)
    p.add_argument('--blocks',type=int,default=1)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--expect-match',action='store_true')
    a=p.parse_args()
    if a.blocks<1 or a.output.exists():p.error('Use positive blocks and new output')
    folder=a.folder
    if folder.is_symlink() or not folder.is_dir() or {x.name for x in folder.iterdir()}!={'buyer.py','model.json'}:
        p.error('Expected a directory containing exactly buyer.py and model.json')
    files={}
    for f in folder.iterdir():
        if f.is_symlink() or not f.is_file() or f.stat().st_size>33554432:p.error('Invalid submission file')
        files[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
    json.loads((folder/'model.json').read_text())
    a.trusted_local=True
    a.entrant_hashes={'submission':files}
    names={k:k for k in ('adaptive_one','adaptive_decompose','adaptive_retry','adaptive')}
    names['submission']=folder.resolve()
    print('Local trusted-process rehearsal. No sandbox.',flush=True)
    rows,scope=contest(panel(split='develop'),names,a,secure=External)
    by={r['policy']:r for r in rows}
    if a.expect_match:
        for k,v in by['adaptive'].items():
            if k!='policy' and v!=by['submission'][k]:raise ValueError('Mismatch '+k)
    if not scope['external_actions']:raise RuntimeError('No external action')
    print(scope['external_actions'],'external decisions',rows[0]['wallets'],'wallets per method')
if __name__=='__main__':main()
