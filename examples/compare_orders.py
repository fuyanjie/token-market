"""Reconcile the worked example on the first development item, without selecting on outcomes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import real
d=real.data()
i=next(i for i,v in enumerate(d['p']) if v==1)
for name in ('D9','G88','J558'):
    r=real.order(d,i,{'choose':lambda view:name},1000*real.SCALE)
    print(name,'correct',r['correct'],'paid',r['paid']/real.SCALE)
    for line in r['receipts']:
        role=line['role']
        print(' ',role,'input',int(d['inputs'][i,real.roles[role]]),'output',line['visible'],'hold',line['hold'],'paid',line['paid'])
