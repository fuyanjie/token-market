from order_sweep import schedule
from studies.tier_choice.buyer_board.board import score

def test_source_schedule():
    assert schedule(7,'gsm')==list(range(48))
    for mode in ('math','mixed'):
        seq=schedule(7,mode)
        assert seq==schedule(7,mode)
        for buyer in range(6):
            for math in (False,True):
                subset=[i for i in seq if i%6==buyer and (i>=28)==math]
                assert subset==sorted(subset)
    assert all(i>=28 for i in schedule(7,'math')[:20])

def test_fractional_quote():
    row=dict(filled=1,correct=1,breach=0,model='7B',units=293.7)
    assert score([row]*20)['spent']==14.685
