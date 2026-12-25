import pytest
from audit_bridge import select_wrong
from studies.tier_choice.buyer_board.board import Receipt,Offer,View,choose

def test_priority_uses_delivered_label_of_exact_order():
    q={0:('s',512,False),2:('s',512,False)}
    label=Receipt(0,1,'s',4,512,0,None)
    def pick(rs,rule='priority'):
        return select_wrong(q,rs,{}, {},rule,2)
    assert pick([label])==(0,1)
    assert pick([label],'backfill')==(2,0)
    assert pick([label,Receipt(1,2,'s',4,512,None,1)])==(2,0)
    with pytest.raises(AssertionError):pick([label._replace(due=3)])

def test_split_updates_each_score_once():
    a=Offer('a','SG','3B',512,1,.8,.8)
    b=a._replace(shop='b',price=1.05)
    r=Receipt(0,1,'a',4,512,1,1)
    v=View(2,'buyer','CN','q',4,3,(a,b),(r,))
    split=v._replace(receipts=(r._replace(breach=None),r._replace(correct=None,due=2)))
    assert choose(split,'reputation')==choose(v,'reputation')==b
    assert choose(split,'quality')==a
