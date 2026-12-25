import csv
import io
import json
import pytest
from studies.tier_choice.buyer_board import blind, board

def test_split(tmp_path):
    folder=tmp_path/'private'
    blind.prepare(folder)
    rows=blind.read(folder/'tasks.jsonl')
    seeds=json.loads((folder/'seeds.json').read_text())
    blind.validate(rows,seeds)
    rows[0]['question']=blind.pools()[1][-1]['question']
    with pytest.raises(ValueError): blind.validate(rows,seeds)

def test_external(monkeypatch):
    v=board.View(1,'b','CN','q',4,1,(),())
    monkeypatch.setattr('sys.stdin',io.StringIO('null\n-1\n'))
    assert blind.external(v) is None
    with pytest.raises(ValueError):blind.external(v)
    with pytest.raises(ValueError):
        blind.payload(v._replace(receipts=(board.Receipt(0,2,'a',4,512,1,1),)))

def test_masked_flow(tmp_path,monkeypatch):
    def fixture(tasks,cache):
        return [dict(task=t.task_id,model=m,delivered=k,correct=0)
                for t in tasks for m in ('3B','7B') for k in (256,512,1024)]
    monkeypatch.setattr(board,'read_panel',fixture)
    chosen={}
    def decide(v):
        if v.step==0:chosen.clear()
        info=blind.payload(v)
        assert not {'gold','seed','actual','correct','bad'} & info.keys()
        for r in v.receipts:assert chosen[r.order]==r.shop
        o=board.choose(v,'price')
        if o:chosen[v.step]=o.shop
        return o
    board.main(seeds=[1000001],out=tmp_path,masked=True,external=decide)
    rows=list(csv.DictReader(open(tmp_path/'custom_orders.csv')))
    assert len(rows)==192 and all(r['correct']=='0' for r in rows)

@pytest.mark.skipif(blind.sys.platform!='darwin',reason='macOS sandbox')
def test_isolation():
    from studies.tier_choice.buyer_board.isolation import isolated
    o=board.Offer('a','CN','3B',512,.7,.8,.8)
    v=board.View(1,'b','CN','q',4,10,(o,o._replace(shop='b',price=.71)),(board.Receipt(0,1,'a',4,512,0,1),))
    with isolated(board,blind.payload,[board.D/'orders.csv']) as decide:
        for rule in ('price','fixed','quality','reputation','paced'):
            assert decide(v,rule)==board.choose(v,rule)
