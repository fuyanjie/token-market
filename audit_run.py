"""Offline acceptance checks in an initialized exercise directory."""
import csv,hashlib,json,math,sys,subprocess,tempfile
from pathlib import Path
from judge.schedule import create,load

def check(ok,label):
    if not ok:raise ValueError(label)

def check_view(x):
    if isinstance(x,dict):
        bad={'score','correct','gold','y','actual','origin','link','truth','model_used','backend','profit','points','ids'}
        check(not set(x)&bad,'unreleased field in view')
        for v in x.values():check_view(v)
    if isinstance(x,list):
        for v in x:check_view(v)

def audit():
    for line in Path('SHA256SUMS').read_text().splitlines():
        h,k=line.split('  ',1)
        check(hashlib.sha256(Path(k).read_bytes()).hexdigest()==h,'changed '+k)
    a=[json.loads(s) for s in Path('paid.jsonl').read_text().splitlines()]
    check(len(a)==40 and [r['time'] for r in a]==list(range(40)),'arrivals')
    money=26000
    for r in a:
        check(abs(sum(z['paid'] for z in r['receipts'])-r['paid'])<1e-5,'invoice')
        money-=r['paid']
        check(abs(money-r['left'])<1e-5 and money>=-1e-6,'wallet')
    views=[json.loads(s)['view'] for s in Path('views.jsonl').read_text().splitlines()]
    check_view(views)
    check(all(not v['feedback'] for v in views),'feedback disabled')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'schedule'
        create(p,2)
        proof=hashlib.sha256(p.read_bytes()).hexdigest()
        check(len(load(p,2,proof)[0])==2,'private openings')
        try:load(p,2,'0'*64)
        except ValueError:pass
        else:raise ValueError('bad commitment accepted')
    reports={}
    for m in 'ABCDEH':
        r=json.loads(subprocess.check_output([sys.executable,'-B','-S','-m','market82','play','--policy','adaptive','--market',m]))
        check(r['n']==40 and abs(r['paid']+r['left']-26000)<1e-5 and r['UG']<=r['U']+.00001,m)
        reports[m]=r['breaches']
    check(reports['H']==0,'honest market')
    print('checked statements, views, private openings, six markets',reports)
    if Path('board').exists():
        info=json.loads(Path('board/scope.json').read_text())
        with open('board/board.csv') as s:board=list(csv.DictReader(s))
        check(len(board)==5 and info['external_actions']>0 and info['isolation']=='trusted-process','score metadata')
        check(all(int(r['wallets'])==6*info['cycles'] for r in board),'rotation')
        check(not Path('board/wallets.csv').exists(),'no individual board')
        print('checked', info['external_actions'],'decisions', info['cycles'],'rotations')
if __name__=='__main__': audit()
