"""Coverage of common download, configuration and accounting failures."""
import contextlib
import copy
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evidence
import real
import scorecard
import tm
import validation


class PackageTests(unittest.TestCase):
    def test_complete_inventory(self):
        self.assertGreater(evidence.manifest(), 100)
        validation.provenance()

    def test_reject_deleted_or_unsafe_manifest_entries(self):
        with tempfile.TemporaryDirectory() as t, patch.object(evidence, 'ROOT', Path(t)):
            (Path(t)/'a').write_bytes(b'a')
            line=hashlib.sha256(b'a').hexdigest()+'  a\n'
            for payload in ('',line,line*2,line.replace('  a','  ../a'),line.replace('  a','  /a')):
                with self.subTest(payload=payload), self.assertRaises(ValueError):
                    (Path(t)/'SHA256SUMS').write_text(payload)
                    evidence.manifest()

    def test_command_flags_are_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as p, contextlib.redirect_stderr(io.StringIO()):
            output=Path(p)/'new'
            for args in ('real --workers 5','shared --pairs 5','check --budget 2',
                         'real --budget -1','all --workers 0','memory --pairs 801',
                         'memory --seeds 0','train-six --panel dev','mix --buyer b.py'):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    tm.options(args.split()+(['--out',str(output)] if not args.startswith('check') else []))
            self.assertFalse(output.exists())
            self.assertEqual(tm.options(['real','--out',str(output)]).budget,1000)
            self.assertEqual(tm.options(['thin','--out',str(output)]).budget,12000)
            for existing in (p,str(ROOT/'unused')):
                with self.assertRaises(SystemExit):
                    tm.options(['real','--out',existing])

    def test_fixed_service_comparison_excludes_other_tracks(self):
        row = dict(track='fixed',panel='transfer',seed=12,budget=1000,buyer='b'*64,
                   splits={'tn':{},'to':{},'ts':{}})
        scorecard.verify_config(row)
        for changes in [dict(panel='dev'),dict(track='public-shared-honest'),dict(budget=999),
                        dict(buyer='missing'),dict(splits={'tn':{}})]:
            with self.assertRaises(ValueError):
                scorecard.verify_config(dict(row,**changes))

    def test_inventory_keeps_only_benchmark_paths(self):
        self.assertFalse(any('/.git/' in line or 'legacy/' in line for line in
                             (ROOT/'SHA256SUMS').read_text().splitlines()))


class ReceiptChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=real.data()
        cls.i=next(i for i,p in enumerate(cls.d['p']) if p==1)
        cls.cash=1000*real.SCALE

    def row(self, name, funds=None, **api):
        cash=self.cash if funds is None else funds
        r=real.order(self.d,self.i,dict(choose=lambda v:name,**api),cash)
        r.update(panel='dev',remaining=cash-r['paid'])
        self.assertIn(r['correct'],scorecard.verify_order(self.d,self.i,r,cash))
        return r

    def test_paths_and_retention(self):
        for key in [None]+real.keys:
            self.row(key)
        self.assertEqual(self.row('K88',after=lambda _:None)['calls'],1)
        for dest in ('V85','D5'):
            r=self.row('D8',after=lambda _:dest,keep=lambda _:True)
            self.assertEqual(r['calls'],2)
            self.assertEqual(r['correct'],int(self.d['y'][self.i,7]))

    def test_affordability_and_paid_abandonment(self):
        for k in ['D8','V88','G88',None]:
            r=self.row(k,funds=0)
            self.assertEqual((r['done'],r['paid'],r['correct']),(0,0,0))
        for k,done in [('V88',1),('G88',0)]:
            j=real.keys.index(k)
            hold=int(self.d['reserve'][self.i,j,0])
            r=self.row(k,funds=hold)
            self.assertEqual((r['calls'],r['done']),(1,done))
            self.assertGreater(r['paid'],0)

    def test_altered_receipts_balances_or_scores_fail(self):
        base=self.row('D9')
        for field in ('paid','remaining','correct','calls','done'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                scorecard.verify_order(self.d,self.i,dict(base,**{field:1-base[field]}),self.cash)
        for key,bad in [('paid','0'),('visible',-1),('role','D4'),('features',[])]:
            r=copy.deepcopy(base)
            r['receipts'][0][key]=bad
            with self.assertRaises(ValueError):
                scorecard.verify_order(self.d,self.i,r,self.cash)

    def test_opt_in_replay_checks_hash_and_retained_answer(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'buyer.py'
            path.write_text('def choose(v):return "D8"\ndef after(v):return "V85"\ndef keep(r):return True\n')
            meta=dict(buyer=scorecard.sha(path),budget=1000)
            row=self.row('D8',after=lambda _: 'V85',keep=lambda _:True)
            amb={1} if len(scorecard.verify_order(self.d,self.i,row,self.cash))>1 else set()
            replay=scorecard.replay_buyer(path,meta,self.d,[self.i],[row],amb)
            self.assertEqual((replay[0]['adopted'],replay[0]['kept_first']),('D8',1))
            path.write_text('raise RuntimeError("changed file must not run")')
            with self.assertRaisesRegex(ValueError,'buyer file hash'):
                scorecard.replay_buyer(path,meta,self.d,[self.i],[row],amb)

    def test_repricing_identifies_one_altered_hold(self):
        damaged=dict(self.d,reserve=self.d['reserve'].copy())
        damaged['reserve'][self.i,0,0]+=1
        with self.assertRaisesRegex(ValueError,'output hold mismatch'):
            validation.billing(damaged,{'dev':[self.i]})

    def test_wrong_summary_and_inconsistent_features_fail(self):
        rows=[self.row('D9')]
        expected=scorecard.totals(rows)
        with self.assertRaises(ValueError):
            scorecard.verify_totals(rows,dict(expected,mean_fee=0))
        damaged=dict(self.d,y=self.d['y'].copy())
        damaged['y'][0,0]=2
        with self.assertRaisesRegex(ValueError,'non-binary'):
            validation.arrays(damaged)
