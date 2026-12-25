import csv,json,tempfile,unittest,zipfile,tarfile,io
from prepare import SPEC,BASE,Path,inspect_file,build
from stage import stage

class Access(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual(len(SPEC),21)
        self.assertEqual(sum(r['kind']=='model' for r in SPEC.values()),11)
        for r in SPEC.values():
            self.assertRegex(r['revision'],'^[0-9a-f]{40}$')
            self.assertTrue(r['terms'].startswith('https://'))
        self.assertIn('ShareAlike',(BASE/'notices/FanOutQA-DATA.txt').read_text())
        self.assertEqual(SPEC['fan']['license'],'CC-BY-SA-4.0')
        with (BASE/'loads.csv').open() as f: rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),667)
        self.assertEqual([sum(int(row[k]) for row in rows) for k in rows[0]],[4000]*4)
    def test_reject(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'fake.json'
            for data in ['<!DOCTYPE html>','version https://git-lfs','[]','[{"x":1}]']:
                p.write_text(data)
                with self.assertRaises(ValueError):inspect_file(p,SPEC['fan']['files'][0])
    def test_stage(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            keys=['live','mu','burst','tanq','wiki','sql','paper']
            for k in keys:
                (root/k).mkdir()
                for f in SPEC[k]['files']:
                    p=root/k/f['name']
                    if k=='mu':
                        with zipfile.ZipFile(p,'w') as z:
                            for split in ['train','dev']:z.writestr('data/musique_ans_v1.0_'+split+'.jsonl','{}')
                            z.writestr('../other','ignored')
                    elif k in ('sql','paper'):
                        with tarfile.open(p,'w:bz2' if k=='sql' else 'w:gz') as z:
                            for part in ['train','dev']:
                                for suffix in (['.jsonl','.tables.jsonl'] if k=='sql' else ['-v0.3.json']):
                                    name=('data/' if k=='sql' else 'qasper-')+part+suffix
                                    z.addfile(tarfile.TarInfo(name),io.BytesIO())
                    else:p.write_text(dict(live='[{"test":1}]',burst='a,b,c\n1,2,3\n',tanq='{}',wiki='PAR1demoPAR1')[k])
            files=stage(root,keys)
            self.assertEqual(len(files),9)
            self.assertFalse((root/'other').exists())
            with self.assertRaises(ValueError):stage(root,keys)
            p=root/'tanq'/'tanq-dev.jsonl'
            p.write_text('{"changed":true}')
            with self.assertRaises(ValueError):build('tanq',root)

if __name__=='__main__':unittest.main()
