from studies.tier_choice.buyer_board.board import View, Offer, Receipt, choose, score

def test_warning_changes_choice():
    a = Offer('a','CN','3B',512,0.7,0.8,0.8)
    b = a._replace(shop='b',price=0.71)
    v = View(6,'buyer','CN','question',4,6,(a,b),())
    assert choose(v,'reputation') == a
    v = v._replace(receipts=(Receipt(0,6,'a',5,512,1,1),))
    assert choose(v,'reputation') == b
    assert choose(v,'quality') == a

def test_unfilled_and_breached_count_in_denominator():
    r = dict(filled=1,correct=1,breach=0,model='3B',units=400)
    result = score([r,dict(r,breach=1),dict(r,filled=0,correct=0,units=0,model='')])
    assert result['good']==1 and result['per100']==100/3
