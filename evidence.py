# 基准文件完整性检查与结果复算。文件名和文件内容分别校验。
"""Recompute public estimates. Never requires question-level records."""
import json
import csv
import hashlib
import math
import re
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parent
SIZES=dict(train=8000,dev=1200,cal=800,tn=2000,ts=1200,to=1200,transfer=4400,total=14400)

def check(ok,msg):
    if not ok: raise ValueError(msg)

def read(name):
    with (ROOT/'data'/(name+'.csv')).open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))

# Fingerprint the sorted *filenames* separately to detect a truncated inventory.
# Content digests in SHA256SUMS cover every packaged file except the list itself.
INVENTORY = 'e43e9fa84763a32f26bdd39cc28d7a9030ad583b72995cac8b47fc2d5ad7ca8d'

def manifest():
    paths = set()
    index = ROOT/'SHA256SUMS'
    check(index.is_file() and not index.is_symlink(), 'missing or linked SHA256SUMS')
    for line in index.read_text(encoding='utf8').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([a-zA-Z0-9_./-]+)', line)
        check(match, 'malformed SHA256SUMS entry')
        expected, name = match.groups()
        path = Path(name)
        check(not path.is_absolute() and path.as_posix()==name and '..' not in path.parts
              and name not in paths and name!='SHA256SUMS', 'duplicate or unsafe path: '+name)
        f = ROOT/path
        check(f.is_file() and f.resolve()==f, 'invalid path: '+name)
        check(hashlib.sha256(f.read_bytes()).hexdigest()==expected, 'checksum mismatch: '+name)
        paths.add(name)
    inventory = hashlib.sha256(chr(10).join(sorted(paths)).encode('utf8')).hexdigest()
    check(inventory==INVENTORY, 'incomplete or changed benchmark inventory')
    return len(paths)

def close(a,b):
    check(math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-9),f'{a} != {b}')

def contracts():
    data=read('contracts')
    grid={(r['view'],r['contract']):r for r in data}
    names=sorted({a for _,a in grid})
    check(len(names)==30 and len(data)==len(grid)==240,'contract coverage')
    for a in names:
        for v,n in SIZES.items(): check(int(grid[v,a]['n'])==n,'denominator')
        for g,parts in [('total',['train','dev','cal','transfer']),('transfer',['tn','ts','to'])]:
            for key in ['correct','steps','paid','valid','empty','at_cap']:
                close(float(grid[g,a][key]),sum(float(grid[p,a][key]) for p in parts))
    return grid,names

def portfolio(weights):
    grid,names=contracts()
    check(type(weights)==dict and weights and set(weights)<=set(names),'unknown or empty contract set')
    check(all(type(w) in (int,float) and 0<=w<=1 for w in weights.values()),'invalid probability')
    close(sum(weights.values()),1)
    out=[]
    for v in ('dev','tn','ts','to','transfer'):
        def expectation(field):
            return sum(float(grid[v,a][field])*w for a,w in weights.items())/SIZES[v]
        out.append(dict(panel=v,n=SIZES[v],accuracy=expectation('correct'),fee=expectation('paid'),
                        steps=expectation('steps')))
    return out

def holm(values):
    result={}
    high=0
    for i,k in enumerate(sorted(values,key=values.get)):
        high=max(high,min(1.,values[k]*(len(values)-i)))
        result[k]=high
    return result

def archive():
    grid,names=contracts()
    sources=read('sources')
    check(sum(int(r['题数']) for r in sources)==14400,'source size')
    check(sum(int(r['材料簇']) for r in sources)==3600,'cluster count')
    buyers=read('buyers')
    result=[]
    for ref in read('reference'):
        name=ref['method']
        group=[r for r in buyers if r['policy']==name]
        check(sorted(int(r['seed']) for r in group)==list(range(77135,77140)),name)
        check(all(int(r['open'])==4400 for r in group),'open denominator')
        row={'method':name,'done':float(ref['done'])}
        for k,v in [('correct','score'),('amount','fee'),('bills','calls')]:
            row[v]=mean(float(r[k])/4400 for r in group)
            close(row[v],float(ref[v]))
        result.append(row)
    by={r['method']:r for r in result}
    check(len(by)==10 and len(buyers)==50,'method count')
    for buyer,contract in [('Direct','D9'),('Fixed','G88')]:
        p=portfolio({contract:1})[-1]
        close(by[buyer]['score'],p['accuracy'])
        close(by[buyer]['fee'],p['fee'])
    base=by['Solo']
    for row in result:
        row['delta_pp']=100*(row['score']-base['score'])
        row['cost_change_pct']=100*(row['fee']/base['fee']-1)
    tests=[]
    for name,raw,adj in [('primary','p','adjusted'),('transfer','joint','holm')]:
        family=read(name)
        p={r['H']:float(r[raw]) for r in family}
        check(len(p)==(6 if name=='primary' else 5),'test family')
        for r in family:
            close(p[r['H']],float(r[raw]))
            close(holm(p)[r['H']],float(r[adj]))
        tests.extend(dict(study=name,H=k,adjusted=w,passed=w<.05) for k,w in holm(p).items())
    for r in read('market'):
        close(mean(float(r['s'+str(i)]) for i in range(5)),float(r['estimate']))
    return sorted(result,key=lambda r:-r['score']),tests


# Display names are part of the public result schema. The archive uses different keys.
METHODS=('Direct','Plan','Fixed','Repeat','Cascade Routing','BEST-Route','MasRouter',
         'CARL','CAP','UniScale','Select-Then-Decompose','CLEAR','PILOT','Solo','Dynamic')
SUPPLEMENT=('BEST-Route','CAP','UniScale','Select-Then-Decompose','CLEAR','PILOT')
SEEDS=tuple(range(77135,77140))
N=4400

def extra():
    """Cross-check development selection, panel identities, calls, settlement and routing."""
    cfg=json.loads((ROOT/'extensions/protocol.json').read_text(encoding='utf8'))
    check(tuple(cfg['grid'])==SUPPLEMENT and tuple(cfg['seeds'])==SEEDS,'frozen scope')
    check(cfg['cash']==1000 and cfg['splits']==[8000,1200,800,2000,1200,1200],'fixed protocol')
    grid=read('extra_dev_selection')
    training=read('extra_training')
    choices=read('extra_decisions')
    scores=read('extra_scores')
    routes=read('extra_routes')
    check((len(grid),len(training),len(choices),len(scores))==(18,90,30,150),'replicate counts')
    pairs={(m,str(s)) for m in SUPPLEMENT for s in SEEDS}
    key=lambda r:(r['method'],r['seed'])
    for src in (training,choices,scores,routes):
        check(set(map(key,src))==pairs,'supplement keys')
    sizes=dict(all=4400,tn=2000,ts=1200,to=1200,weak_clean=4324)
    check(len({(key(r),r['initial']) for r in routes})==len(routes),'unique route counts')
    check(len({(key(r),r['grid']) for r in training})==90,'unique fits')
    output=[]
    for m in SUPPLEMENT:
        hp=cfg['grid'][m]
        options=[r for r in grid if r['method']==m]
        check(sorted(int(r['grid'])for r in options)==[0,1,2],m+' dev grid')
        for r in options:
            close(float(r['param']),hp[int(r['grid'])])
            check(int(r['dev_tasks'])==1200 and int(r['seeds'])==5,'dev denominator')
            close(float(r['objective']),float(r['accuracy'])-cfg['dev_penalty']*float(r['fee'])/cfg['cash'])
        best=max(options,key=lambda r:(float(r['objective']),-float(r['fee']),-int(r['grid'])))
        check([r for r in options if r['selected']=='1']==[best],m+' selected setting')
        for s in SEEDS:
            same=lambda r:key(r)==(m,str(s))
            fits=list(filter(same,training))
            check(len(fits)==3 and all(int(r['rows'])==8000 for r in fits),m+' fit')
            for f in fits:
                check(f['selected']==str(int(f['grid']==best['grid'])),m+' frozen')
                close(float(f['parameter']),hp[int(f['grid'])])
                check(int(f['chosen_only'])=={'UniScale':8000,'PILOT':6400}.get(m,0),'streamed feedback')
                check(int(f['prior_cells'])==(14400 if m=='PILOT' else 0),'prior sample')
            arms=next(r['actions'].split('|') for r in fits if r['selected']=='1')
            split={r['panel']:r for r in scores if same(r)}
            check(set(split)==set(sizes),'reported panels')
            for p,n in sizes.items():
                r=split[p]
                check(int(r['n'])==n==4*int(r['clusters']),m+' '+p+' clusters')
                check(0<=int(r['correct'])<=int(r['done'])<=n and 0<=float(r['amount'])<=n*cfg['cash'],'valid totals')
            a=split['all']
            picked=[r for r in routes if same(r)]
            check(all(r['initial'] in arms+['STOP'] for r in picked),'cached path support')
            for k in ('n','correct','amount','bills','done'):
                close(float(a[k]),sum(float(split[p][k])for p in ('tn','ts','to')))
                if k!='done':close(float(a[k]),sum(float(r['calls' if k=='bills' else k])for r in picked))
            dec,=[r for r in choices if same(r)]
            close(float(dec['parameter']),float(best['param']))
            close(float(dec['holds'])-float(dec['returned']),float(a['amount']))
            check(int(dec['n'])==N and 0<=float(dec['max_cash'])<=cfg['cash'],'authorization')
            check(int(dec['extra_paid'])==int(dec['keep'])+int(dec['adopt'])<=int(dec['extra_asked']),'paid decisions')
            check(int(dec['corrected'])+int(dec['spoiled'])<=int(dec['adopt']),'adoption')
            check(int(dec['stop'])==sum(int(r['n']) for r in picked if r['initial']=='STOP'),'abstentions')
            check(int(a['done'])+int(dec['stop'])<=N,'submission count')
            output.append(a)
    return output


def build_tables():
    """Canonical fifteen-row view plus seed totals and the selected wallet contrast."""
    rows,tests=archive()
    labels={'Cascade':'Cascade Routing','Econ90':'Dynamic'}
    old={labels.get(r['method'],r['method']):r for r in rows if r['method']!='Q'}
    new=extra()
    seeds=[]
    for name in METHODS:
        for s in SEEDS:
            if name in old:
                a,=[r for r in read('buyers') if r['policy']==old[name]['method'] and int(r['seed'])==s]
            else:
                a,=[r for r in new if r['method']==name and int(r['seed'])==s]
            seeds.append(dict(method=name,seed=s,n=N,correct=int(a['correct']),amount=float(a['amount']),
                              bills=int(a['bills'])))
    board=[]
    for name in METHODS:
        group=[r for r in seeds if r['method']==name]
        check(len(group)==5, 'five paired seeds')
        out=dict(method=name,n=N,clusters=1100,seeds=5)
        for k,v in [('correct','score'),('amount','fee'),('bills','calls')]:
            out[v]=mean(r[k]/N for r in group)
        out['done']=old[name]['done'] if name in old else mean(int(r['done'])/N for r in new if r['method']==name)
        b=old['Solo']
        out['delta_pp']=(out['score']-b['score'])*100
        out['cost_change_pct']=(out['fee']/b['fee']-1)*100
        out['source']='supplement' if name in SUPPLEMENT else 'archive'
        board.append(out)
    for r in board:
        r['frontier']=int(not any(p['score']>=r['score'] and p['fee']<=r['fee'] and
            (p['score']>r['score'] or p['fee']<r['fee']) for p in board))
    check_panels(board,seeds)
    market=[dict(r,strategy='Dynamic') for r in read('market') if r['strategy']=='Econ90']
    check(len(board)==15 and len(seeds)==75 and len(market)==6,'public table sizes')
    return {'fixed_service':board,'fixed_seeds':seeds,'wallet':market},tests


def reproduce():
    tables,tests=build_tables()
    for name,rows in tables.items():
        data=read(name)
        check(len(rows)==len(data),name+' rows')
        for x,y in zip(rows,data):
            check(set(x)==set(y),name+' fields')
            for k,v in x.items():
                if isinstance(v,float): close(float(y[k]),v)
                else: check(str(v)==y[k],name+' '+k)
    return sorted(tables['fixed_service'],key=lambda r:-r['score']),tests


def check_panels(board,seeds):
    """Match the raw arrival totals in all three panels and both archives, seed by seed."""
    rows=read('fixed_panels')
    data={(r['method'],int(r['seed']),r['panel']):r for r in rows}
    check(len(data)==len(rows)==375,'panel count')
    extra_index={(r['method'],int(r['seed']),r['panel']):r for r in read('extra_scores')}
    parts=('tn','ts','to')
    for r in seeds:
        key=r['method'],r['seed']
        group={p:data[(*key,p)] for p in ('all',*parts,'weak_clean')}
        for p,n in [('all',4400),('tn',2000),('ts',1200),('to',1200),('weak_clean',4324)]:
            a=group[p]
            check(int(a['n'])==4*int(a['clusters'])==n,'core denominator')
            check(int(a['wide'])==dict(all=1098,tn=498,ts=300,to=300,weak_clean=1081)[p],'broad denominator')
            check(0<=int(a['correct'])<=int(a['done'])<=n,'submitted')
            check(int(a['done'])<=int(a['bills'])<=3*n,'role count')
            check(0<=float(a['amount'])/n<=float(a['max_cash'])<=1000,'fixed-service cash')
            if key[0] in SUPPLEMENT:
                old=extra_index[(*key,p)]
                for c in ('amount','done','correct','bills'):
                    close(float(a[c]),float(old[c]))
        for k in ('n','correct','amount','bills','done'):
            val=float(group['all'][k])
            close(val,sum(float(group[p][k])for p in parts))
            if k!='done':close(val,float(r[k]))
        r.update(done=int(group['all']['done']),max_cash=float(group['all']['max_cash']))
        close(r['max_cash'],max(float(group[p]['max_cash']) for p in parts))
    intervals=read('fixed_intervals')
    check(len(intervals)==15,'paired intervals')
    for b in board:
        close(b['done'],mean(r['done']/N for r in seeds if r['method']==b['method']))
        z,=[a for a in intervals if a['method']==b['method']]
        check((z['n'],z['core_groups'],z['seeds'],z['resamples'])==('4400','1100','5','10000'),'paired design')
        solo=next(x for x in board if x['method']=='Solo')
        for c,v in [('accuracy_pct',b['score']*100),('fee',b['fee']),
                    ('vs_solo_pp',b['delta_pp']),('vs_solo_fee',b['fee']-solo['fee'])]:
            close(float(z[c]),v)
            check(float(z[c+'_lo'])<=v+1e-7 and float(z[c+'_hi'])>=v-1e-7,'interval order')
