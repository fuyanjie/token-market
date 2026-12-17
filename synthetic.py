"""Generated engineering fixtures. No upstream examples, fitted weights or generations."""
from random import Random
from itertools import product
import json,csv
from market82.dataio import DEFAULT,save_deck
from market82.catalog import MODEL,LEVEL
from market82.datacard import SOURCES

def card(kind,rng,models):
    a=rng.randrange(80,440)
    task=dict(kind=kind,words=a//5,numbers=rng.randrange(9),percentage=rng.randrange(2),
              grid_rows=rng.randrange(2,22),documents=rng.randrange(1,10),
              similarity=[round(rng.random(),4) for _ in range(24)])
    if kind=='bundle':task['rows']=['ratio','quantity','other']*2
    if kind=='tanq':task['columns']=2
    c=dict(task=task,nodes=[],edges={},first={})
    first=c['first']
    nodes=c['nodes']
    hard=rng.uniform(-.15,.15)
    def add(role,stage=False,link=False,quality=0.,count=0):
        i=len(nodes)
        if stage:first[role]=i
        if role=='direct':shown=models
        elif role=='read':shown=[m for m in models if LEVEL[m]==2]
        elif role.startswith('item') or role=='bulk':shown=[m for m in models if LEVEL[m]==3]
        else:shown=[m for m in models if LEVEL[m]>=2]
        cap=256 if role in ('direct','plan','skim','events') else 128 if role in ('read','solve','bulk') or kind in ('live','sql','tanq','bundle') else 64
        if role.startswith('item'):cap=64
        if role.startswith('unit'):cap=42
        node=dict(role=role,shown=shown,equal=cap,inputs={},records={})
        nodes.append(node)
        if role.startswith('verify'):node['draft']='text'
        for m in models:
            n=rng.randint(8,154 if role=='plan' or link else 88)
            node['inputs'][m]=a+LEVEL[m]*3+int(90*quality)+rng.randrange(24)
            u=rng.random()
            ok=u<.21+.135*LEVEL[m]+hard+quality+.07*(role=='plan')
            rowdraw=[rng.random() for _ in range(6)]
            variants=node['records'][m]={}
            for lim in sorted({256,128,48,cap}):
                if lim!=256 and n<=lim:continue
                v=min(n,lim)
                complete=v==n
                y=int(ok and complete)
                sig=dict(chars=v*3,numbers=int(v/10),missing=not complete,lines=1)
                score=dict(y=y,points=float(y))
                rec=dict(n=v,native=256,visible=v,signal=sig,score=score,origin='synthetic')
                if kind=='bundle':
                    ids=range(1,7) if role in ('direct','plan') else range(1,4) if role=='left' else range(4,7) if role=='right' else [int(role[-1])]
                    filled=[j for j in ids if (complete or j<3) and rowdraw[j-1]<.9]
                    good=[j for j in filled if rowdraw[j-1]<.35+.12*LEVEL[m]+hard]
                    sig.update(filled=filled,format_errors=0)
                    score.update(filled=filled,ids=good,extra=0,y=int(len(good)==6),points=len(good)/6)
                if link:
                    rec.update(link=int(complete),score={})
                    sig.update(entries=int(complete),items=2*int(complete))
                elif kind=='fan':
                    sig['pairs']=2
                    if role.startswith('verify'):
                        score['delta']=y if count==0 else y-1
                    elif role.startswith('item'):score.update(hits=y,expected=2,offered=1)
                    else:score.update(hits=2*y,expected=2,offered=2)
                    if role=='direct':rec['verify']=y
                if kind=='wiki':sig['option']=complete
                if kind in ('fin','tat'):sig['valid']=complete
                variants[str(lim)]=rec
        return i
    for role in ('direct','plan'):add(role,True)
    if kind=='bundle':
        for role in ['left','right']+[f'{k}{i}' for k in ('fix','unit') for i in range(1,7)]:add(role,True)
        return c
    if kind=='fan':
        for state in (0,1):
            c['edges'][f'verify/open:{state}']={'next':{f'verify{i}':add(f'verify{i}',count=state) for i in (1,2)}}
    if kind=='paper':add('skim',True)
    if kind=='live':add('events',True)
    local=kind in ('live','sql','tanq')
    if local:
        y=int(rng.random()<.27)
        c['local']=dict(y=y,points=float(y))
    roots=['read'] if kind in ('fan','paper','fin','mu') else ['left','right']
    groups=[('',roots)]
    if kind in ('live','tanq'):groups.append(('fields/',['shots','fouls'] if kind=='live' else ['attributesA','attributesB']))
    for prefix,roles in groups:
        for role in roles:add(role,True,True)
        for links in product((0,1),repeat=len(roles)):
            edge={'next':{}}
            if local or (kind=='wiki' and all(links)):
                y=int(all(links) and rng.random()<.65)
                edge['executable']=dict(y=y,points=float(y))
            if not local:
                for role in (['item1','item2','bulk'] if kind=='fan' else ['solve']):
                    edge['next'][role]=add(role,quality=.16 if all(links) else -.20)
            for mode in ('open','equal'):
                c['edges'][prefix+mode+':'+','.join(map(str,links))]=edge
    return c

def generate(folder,ten=False):
    models=[m for m in MODEL if ten or m.startswith('q')]
    for seed,name in [(811,'train'),(912,'dev-main')]:
        rng=Random(seed)
        cards=[card(k,rng,models) for k in SOURCES for _ in range(24)]
        save_deck(cards,folder/(name+'.jsonl.gz'))
    for label,scale in [('runtime',1),('batch',.55)]:
        rates={m:[.04,.00018,.025*scale*(1+.22*LEVEL[m])] for m in models}
        (folder/(('' if ten else 'pilot_')+label+'.json')).write_text(json.dumps(rates))
    with (folder/'train_only_clusters.csv').open('w') as f:
        w=csv.writer(f)
        w.writerow(['task','kind','source_cluster'])
        w.writerows((i,c['task']['kind'],i) for i,c in enumerate(cards))
    (folder/'synthetic.json').write_text(json.dumps(dict(synthetic=True,models=models,train_seed=811,development_seed=912)))
