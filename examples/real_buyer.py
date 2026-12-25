"""Train a simple format-based buyer. No access to evaluation rewards."""
import numpy as np
def fit(train):
    global table
    table={}
    for fmt in np.unique(train['fmt']):
        subset=train['fmt']==fmt
        paid=train['paid'][subset]
        peak=(train['reserve'][subset]+paid.cumsum(-1)-paid).max(-1)
        q=train['y'][subset]*(peak<=1000*train['scale'])
        utility=q-.12*paid.sum(-1)/train['scale']/1000
        table[int(fmt)]=train['menu'][utility.mean(0).argmax()]

def choose(view):
    return table.get(view['format'],'D9')

def after(view):
    if view['receipt']['role'] in ('D5','D8') and view['receipt']['visible']==0:
        return next((k for k in view['legal'] if k.startswith('V')),None)
    return view['plan']
