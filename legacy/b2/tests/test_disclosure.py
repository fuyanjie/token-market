from types import SimpleNamespace as Obj

import pytest
from tokenmarket.disclosure import MODES,QualityDisclosure

def test_all_modes_use_listing_until_feedback_arrives():
    options=[('a',.6,.01),('b',.9,.10)]
    for mode in MODES:
        p=QualityDisclosure(mode)
        assert p.evaluate(mode,Obj(value_per_correct=1),options)=='b'
    with pytest.raises(ValueError):
        QualityDisclosure('private_truth')

def test_small_sample_and_tie_handling():
    p=QualityDisclosure('rate_count')
    for sid, outcomes in [('a',[1]),('b',[1]*9+[0])]:
        p.deliver([Obj(seller=Obj(id=sid),correct=y) for y in outcomes])
    options=[('a',.5,.01),('b',.9,.01)]
    buyer=Obj(value_per_correct=1)
    assert p.evaluate('rate',buyer,options)=='a'
    assert p.evaluate('rate_count',buyer,options)=='b'
    assert p.count['a']==1 and p.count['b']==10

def test_budget_and_tiers():
    p=QualityDisclosure('tier')
    a,b,c=[Obj(id=k) for k in 'abc']
    for s,n in [(a,1),(b,2),(c,2)]:
        p.deliver([Obj(seller=s,correct=j<n) for j in range(2)])
    buyer=Obj(value_per_correct=1,remaining=.5)
    assert p.choose(buyer,[a,b,c],lambda s:.5,lambda s:dict(a=.01,b=.1,c=.8)[s.id])==b
    assert p.choose(buyer,[c],lambda s:.5,lambda s:.8) is None
