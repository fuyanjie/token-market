import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import evidence, demo, market
from examples.buyer import choose

class Benchmark(unittest.TestCase):
    def test_replay(self):
        board,_=evidence.reproduce()
        self.assertEqual(len(board),15)
        self.assertCountEqual([r['method'] for r in board], evidence.METHODS)
        self.assertEqual([r['score'] for r in board if r['method']=='Dynamic'],[11956/22000])
        self.assertEqual([r['method'] for r in board if r['done']<1 and r['frontier']],['MasRouter','CAP'])
        self.assertEqual(evidence.portfolio({'D9':1})[-1]['accuracy'],1878/4400)
        for case in ({},{'Y58':1},{'D9':-1},{'D9':0.9},{'D9':True}):
            self.assertRaises(ValueError,evidence.portfolio,case)

    def test_wallet(self):
        a,trace=demo.play(choose)
        self.assertEqual((a,trace),demo.play(choose))
        self.assertEqual(len(trace),240)
        self.assertGreater(a['rejected'],0)
        self.assertGreater(a['attempts'],40)
        cap={}
        cash=[demo.D(12000)]*6
        for row in trace:
            i=row['seat']
            for o in row['orders']:
                if o.get('rejected'):
                    self.assertEqual(o['paid'],'0')
                    continue
                j=(row['round'],o['wave'],o['shop'])
                cap[j]=cap.get(j,0)+1
                self.assertLessEqual(cap[j],2)
                self.assertLessEqual(demo.D(o['hold']),cash[i])
                self.assertEqual(demo.D(o['hold'])-demo.D(o['refund']),demo.D(o['paid']))
                self.assertEqual(demo.D(o['paid']),market.bill((o['shop'],o['model']),o['step'],o['inputs'],o['billed']))
                cash[i]-=demo.D(o['paid'])
            self.assertEqual(cash[i],demo.D(row['balance']))

    def test_failures(self):
        def inspect(v):
            self.assertNotIn('answer',v)
            self.assertFalse(v['offers'])
            return None
        self.assertEqual(demo.play(inspect,budget=0)[0]['ug40'],0)
        self.assertRaises(ValueError,demo.play,lambda v:['ghost','M0','merge'])
        self.assertRaises(ValueError,demo.play,lambda v:[v['offers'][0]['shop'],v['offers'][0]['model'],'merge'])
        self.assertRaises(ValueError,demo.play,choose,budget=-1)

    def test_binding(self):
        seen=[]
        def agent(v):
            for a in v['offers']:
                self.assertEqual(set(a),{'shop','model','name','price_in','price_out','available','hold'})
            if v['first']:
                self.assertNotIn('ok',v['first'])
                if v['first']['kind']=='notes':
                    self.assertEqual(v['actions'],['merge'])
                    seen.append(v['round'])
            return choose(v)
        _,t=demo.play(agent,stress=True)
        self.assertTrue(seen)
        self.assertTrue(any(not o.get('ok',True) for r in t for o in r['orders']))

    def test_shops(self):
        m=market.Market()
        self.assertEqual(len(m.view()),108)
        self.assertEqual(len({r['shop'] for r in m.view()}),36)
        k=next(iter(market.rows))
        before=m.z[k]
        for t in range(1,6):
            m.begin(t)
            self.assertIsNone(m.allocate(k,authorized=False))
            for _ in range(2): self.assertIsNotNone(m.allocate(k,authorized=True))
            self.assertIsNone(m.allocate(k,authorized=True))
        self.assertEqual(m.z[k],min(2,before+1))
        self.assertRaises(ValueError,m.begin,7)
        for key in market.rows:
            model,limit,floor=market.contract(key,160,True)
            self.assertIn((key[0],model),market.rows)
            self.assertRaises(ValueError,market.settle,(key,0),160,100,limit+1,True)
            self.assertEqual(market.settle((key,0),160,100,0,True)['billed'],floor)

if __name__=='__main__': unittest.main()
