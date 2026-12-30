import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import market
import oversight
import real
import source_check
import submission
import ten_pass


class Access(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = real.data()

    def test_orders(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'submit'
            a = '{"id":"abc","contract":"D9"}\n'
            path.write_text(a)
            self.assertEqual(submission.read_orders(path, {'abc':0}), {'abc':'D9'})
            for bad in [a+a, a.replace('D9','fake'), '', a.replace('abc','ab')]:
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    submission.read_orders(path, {'abc':0})

    def test_invoice(self):
        key = next(k for k in market.rows if market.contract(k,96,True)[2])
        for audit in (True,False):
            row = oversight.invoice((key,0),100,1,96,audit)
            self.assertTrue(row['breach'])
            self.assertEqual(row['refund']>0, audit)
            if audit:
                self.assertEqual(row['charge']-row['refund'],int(market.bill(key,0,100,1)*real.SCALE))

    def test_wallet(self):
        stream = io.StringIO()
        idx = np.flatnonzero(self.d['p']==1)[:240].tolist()
        data = oversight.play({'choose':lambda _: 'D9'}, self.d, idx, 15200, 77135, 1, stream)
        balances = [0]*6
        for line in stream.getvalue().splitlines():
            r = json.loads(line)
            if r['position']%40==0:
                balances[r['seat']] = 15200*real.SCALE
            balances[r['seat']] -= r['metrics']['paid']
            self.assertEqual(r['cash'], balances[r['seat']])
        self.assertTrue(all(x['n']==240 for x in data))

    def test_source(self):
        d = self.d
        r = dict(row=0, contract='F558', source='example', snapshot='demo',
                 panel=real.parts[d['p'][0]], material_sha256='0'*64,
                 grade=int(d['y'][0,real.keys.index('F558')]), steps=[])
        hashes = []
        for j, role in enumerate(real.book['F558']):
            a = real.roles[role]
            r['steps'].append(dict(inputs=int(d['inputs'][0,a]), outputs=int(d['outputs'][0,a]),
                                   response=role, role=role, parents=hashes.copy() if j==2 else []))
            hashes.append(hashlib.sha256(role.encode()).hexdigest())
        def run():
            return source_check.check([json.dumps(r)],d,{'example':'demo'})
        self.assertEqual(run()['roles'],3)
        r['steps'][1]['parents'] = hashes[:1]
        with self.assertRaises(ValueError):
            run()

    def test_independent_resampling(self):
        d = self.d
        r = dict(row=0, contract='K88', source='example', snapshot='demo',
                 panel=real.parts[d['p'][0]], material_sha256='0'*64,
                 grade=int(d['y'][0,real.keys.index('K88')]), steps=[])
        hashes = []
        for j, role in enumerate(real.book['K88']):
            a = real.roles[role]
            r['steps'].append(dict(inputs=int(d['inputs'][0,a]), outputs=int(d['outputs'][0,a]),
                                   response=role, role=role, parents=hashes.copy() if j==2 else []))
            hashes.append(hashlib.sha256(role.encode()).hexdigest())
        def run():
            return source_check.check([json.dumps(r)],d,{'example':'demo'})
        self.assertEqual(run()['roles'],3)
        r['steps'][1]['parents'] = hashes[:1]
        with self.assertRaises(ValueError):
            run()

    def test_epochs(self):
        pr = ten_pass.c.get(real.HOME/'interventions.npz')
        domain = self.d['d'][pr['base'][0]]
        seq = ten_pass.schedules(domain,77135,0)
        np.testing.assert_equal(seq['T'][:720],seq['C'][:720])
        np.testing.assert_equal(seq['T'][720:],seq['M'][720:])
        self.assertTrue(all((np.bincount(domain[b])==5).all() for b in seq['M']))
        self.assertTrue(all(len(set(domain[b]))==1 for b in seq['C']))

    def test_heads(self):
        bank = {k:np.zeros((5,90)) for k in ['Stack','Shrink','Relative','Neural','Format']}
        heads = [np.ones((5,n)) for n in [30,30,13,13,30]]
        rows = list(ten_pass.predictions(bank,heads,np.arange(5),(.2,.1,.4)))
        self.assertEqual(len(rows),6)
        np.testing.assert_allclose(rows[-1][2][:,13:],.28)
        np.testing.assert_allclose(rows[2][2],.3)
