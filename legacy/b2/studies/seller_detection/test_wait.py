from collections import Counter
from allocation import choose

def test_wait_expires_and_is_not_a_ban():
    q={1:('a',3,True),2:('b',3,True)}
    count=Counter(a=1)
    # With equal priority, recency still applies.
    assert choose(q,count,'wait',3,{'b':5})==2
    q={1:('b',3,True),2:('a',3,True)}
    assert choose(q,count,'missing',3)==1
    assert choose(q,count,'wait',3,{'b':5})==2
    assert choose(q,count,'wait',5,{'b':5})==1
    count['b']=1
    assert choose(q,count,'wait',5,{'b':5})==2
