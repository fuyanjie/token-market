"""CPU-only training for the synthetic smoke run. Full rollout training: python -m market82.learn."""
from market82.dataio import panel,DEFAULT
from market82.calibrate import train
from market82 import learn
from market82.terms import regime
from market82.fit import fit
from tempfile import TemporaryDirectory
from pathlib import Path
import json

def quick():
    cards=panel()
    mixed='ll' in cards[0]['nodes'][0]['shown']
    target=DEFAULT.parent
    with (target/'calibration.json').open('x') as f:
        json.dump(train(cards,1),f)
    labels=learn.folds(cards)
    with TemporaryDirectory() as tmp:
        # Small training rehearsal: one held-out fold. No development feedback.
        subset=[c for i,c in enumerate(cards) if labels[i]!=0]
        w=fit(subset,'open',mixed)
        w['horizon']=40
        name=Path(tmp)/'fold.json'
        name.write_text(json.dumps({'open-'+('mixed' if mixed else 'qwen'):w}))
        learn.initialize(cards,labels,[name])
        cfg=regime('E',layout=739109, order=112123, supply='mixed' if mixed else 'qwen',
                   pilot=not mixed, budget=650, seconds=6.4, queue=.5,quantum=.75)
        rows=learn.one_condition((0,cfg,0))
        if not rows:raise ValueError('No eligible interventions; use full training')
        learn.learn(rows,target/'rollout.json')

if __name__=='__main__':quick()
