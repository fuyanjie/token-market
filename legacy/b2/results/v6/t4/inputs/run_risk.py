"""Analyze completed T4 logs from the frozen supplement protocol."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path.cwd()
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from tokenmarket.config import load_config
from tokenmarket.roster import materialize
from tokenmarket import t4_export as ex
from tokenmarket import t4_models as models
from check_t4_leakage import check

OUT=Path(__file__).resolve().parent
A=['quoted_price_mean','declared_model','listed_quality_mean','seller_jurisdiction','n_attempts','n_served']
FEATURES={'A':A,'B':ex.whitelist_columns(drop_latency=True),'C':ex.whitelist_columns()}
TRAIN=set(range(20,62))
TEST=set(range(62,80))

def save(path,rows):
    with path.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def load_joined(folder,split):
    def read(kind):
        with (folder/f'{kind}_{split}.csv').open() as f: return list(csv.DictReader(f))
    feats,labels=read('features'),read('labels')
    key=lambda r:(r['run_id'],r['seller_key'])
    lab={key(r):r for r in labels}
    assert len(feats)==len(labels)==len(lab)==len({key(r) for r in feats})
    result=[]
    for row in feats:
        t=lab[key(row)]
        target=int(t['n_target_served'])
        y=int(t[ex.LABEL]) if t[ex.LABEL]!='' else None
        assert (y is None)==(target==0)
        result.append((row,y))
    return result
def boot(diffs):
    if not diffs: return None
    x=np.asarray(diffs)
    rng=np.random.default_rng(20261125)
    boot=np.mean(rng.choice(x,(10000,len(x)),replace=True),axis=1)
    return [float(x.mean()),*map(float,np.quantile(boot,[.025,.975]))]
def main():
    report={}
    per_market=[]
    predictions=[]
    for method in ('fixed_audit_a0.10','pilot'):
        folder=OUT/'t4'/method
        files=[OUT/'t4/logs'/f'{method}__pi1__seed{s}.jsonl' for s in sorted(TRAIN|TEST)]
        records=ex.read_records(files)
        assert {int(r['seed']) for r in records} == TRAIN|TEST
        counts=Counter(int(r['seed']) for r in records if r['final'])
        assert len(counts)==60 and set(counts.values())=={480}
        cfg=materialize(load_config(str(ROOT/'configs/v1.0/scale.yaml')))
        meta=ex.export_t4(records,str(folder),cfg,TRAIN)['manifest'];del records
        assert set(meta['train_seeds'])==TRAIN and set(meta['test_seeds'])==TEST
        offenders,notes=check([str(folder/f'features_{s}.csv') for s in ('train','test')],
                              [str(folder/f'labels_{s}.csv') for s in ('train','test')])
        train_all=load_joined(folder,'train');test_all=load_joined(folder,'test')
        train=[(f,y) for f,y in train_all if y is not None]
        test=[(f,y) for f,y in test_all if y is not None]
        y=np.array([y for _,y in test])
        assert len({v for _,v in train})==2
        scores={}
        for name,cols in FEATURES.items():
            ex.assert_public(cols)
            enc=models.Encoder(cols).fit([r for r,_ in train])
            fit=models.LogisticRegression().fit(enc.transform([r for r,_ in train]),np.array([v for _,v in train]))
            scores[name]=fit.predict(enc.transform([r for r,_ in test]))
            assert np.isfinite(scores[name]).all()
        for i,(r,v) in enumerate(test):
            predictions.append(dict(method=method,seed=int(r['seed']),seller_key=r['seller_key'],y=v,
              **{k:float(sc[i]) for k,sc in scores.items()}))
        condition=dict(train_features=len(train_all),train_labelled=len(train),train_positive=sum(v for _,v in train),
                       test_features=len(test_all),test_labelled=len(test),test_positive=int(y.sum()),
                       leakage_offenders=offenders,leakage_notes=notes)
        for subset in ('all','overlap'):
            subset_rows=[]
            for s in sorted(TEST):
                def eligible(r):
                    return int(r['seed'])==s and (subset=='all' or ('1.5B' in r['declared_model'] and .17<=float(r['quoted_price_mean'])<=.21))
                idx=np.array([i for i,(r,_) in enumerate(test) if eligible(r)],int)
                truth=y[idx]
                row=dict(method=method,subset=subset,seed=s,features=sum(eligible(r) for r,_ in test_all),
                         labelled=len(truth),positive=int(truth.sum()),both=len(set(truth))==2,
                         prevalence=float(truth.mean()) if len(truth) else None)
                for k,sc in scores.items():
                    for m,fn in models.METRICS.items(): row[k+'_'+m]=fn(truth,sc[idx])
                per_market.append(row);subset_rows.append(row)
            paired=[r for r in subset_rows if r['both']]
            condition[subset]=dict(markets=len(paired),labelled=sum(r['labelled'] for r in subset_rows),
              positive=sum(r['positive'] for r in subset_rows),n_features=sum(r['features'] for r in subset_rows),
              ap={k:float(np.mean([r[k+'_ap'] for r in paired])) if paired else None for k in scores},
              prevalence_paired=float(np.mean([r['prevalence'] for r in paired])) if paired else None,
              delta_B_A=boot([r['B_ap']-r['A_ap'] for r in paired]),
              delta_C_B=boot([r['C_ap']-r['B_ap'] for r in paired]))
        report[method]=condition
    save(OUT/'t4_markets.csv',per_market)
    save(OUT/'t4_scores.csv',predictions)
    (OUT/'t4_summary.json').write_text(json.dumps(report,indent=2,allow_nan=False))
if __name__=='__main__': main()
