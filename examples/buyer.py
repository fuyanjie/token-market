"""Public two-wave example. Return a purchase or None, never a free answer."""
from decimal import Decimal

def choose(view):
    long=len(view['task']['values'])>=16
    if view['wave']==2:
        if view['first']['kind']!='notes':
            return None
        models,kind=['M8','M5','M2'],'merge'
    elif long and Decimal(view['balance'])>1200:
        models,kind=['M2','M5'],'notes'
    else:
        models,kind=['M8','M2','M1'],'answer'
    for m in models:
        offers=[x for x in view['offers'] if x['model']==m]
        if offers:
            shop=min(offers,key=lambda x:Decimal(x['hold']))['shop']
            return [shop,m,kind]
    return None
