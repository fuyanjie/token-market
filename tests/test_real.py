import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import real as r
import numpy as np
class OpenTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.d=r.data()
    cls.ix=np.where(cls.d['p']>=3)[0]
 def test_disjoint(self):
    for col in ('g',):
        self.assertEqual(sum(len(set(self.d[col][self.d['p']==i])) for i in range(6)),3600)
    self.assertEqual(len(self.ix),4400)
 def test_replay(self):
    for name in r.keys:
        j=r.keys.index(name)
        # check entire panel, all steps, without credit constraints
        for i in self.ix[::97]:
            a=r.order(self.d,i,{'choose':lambda v:name},10**16)
            self.assertEqual(a['correct'],self.d['y'][i,j])
            self.assertEqual(a['calls'],len(r.book[name]))
            self.assertEqual(a['paid'],self.d['paid'][i,j].sum())
 def test_stop_and_cash(self):
    for name in [None,'D9','G88']:
        v=r.order(self.d,self.ix[0],{'choose':lambda v:name},0)
        self.assertEqual(v['calls']+v['paid']+v['correct'],0)
 def test_public(self):
    i=self.ix[0]
    def first(v):
        self.assertEqual(set(v),set('x extra format size remaining menu balance'.split()))
        return 'D5'
    def after(v):
        self.assertEqual(v['receipt']['role'],'D5')
        self.assertNotIn('correct',v['receipt'])
        return 'V58'
    v=r.order(self.d,i,dict(choose=first,after=after,keep=lambda _:True),10**16)
    self.assertEqual(v['correct'],self.d['y'][i,4])
    self.assertEqual(v['calls'],2)
    self.assertEqual(v['paid'],self.d['paid'][i,r.keys.index('V58')].sum())
 def test_no_cross_prefix(self):
    for bad in ['G58','V85','K88','G88']:
        with self.assertRaises(ValueError):r.order(self.d,self.ix[0],dict(choose=lambda v:'D5',after=lambda v:bad),10**15)
 def test_cascade(self):
    i=self.ix[0]
    a=r.order(self.d,i,dict(choose=lambda v:'D5',after=lambda v:'D9'),10**16)
    self.assertEqual(a['correct'],self.d['y'][i,8])
    self.assertEqual(a['calls'],2)
    self.assertEqual(a['paid'],self.d['paid'][i,[4,8]].sum())
if __name__=='__main__':unittest.main()
