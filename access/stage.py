"""Construct local, non-publishable training inputs from checked devices. No inference."""
import argparse, json, tarfile, zipfile, shutil, tempfile
from prepare import BASE, SPEC, Path, require, build, digest

def stage(root,keys):
    root=root.resolve()
    dest=root/'staged'
    require(not dest.exists() and not root.is_relative_to(BASE.parent),'Use a new staging location outside this repository')
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        base=Path(scratch)/'inputs'
        base.mkdir()
        def save(stream,name):
            p=base/name
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as out: shutil.copyfileobj(stream,out)
        for k in keys:
            require(not (root/k).is_symlink(),'Symlink')
            build(k,root)
            for f in SPEC[k]['files']:
                name=f['name']
                p=root/k/name
                if k=='mu':
                    needed={'musique_ans_v1.0_'+part+'.jsonl' for part in ['dev','train']}
                    with zipfile.ZipFile(p) as z:
                        for item in z.infolist():
                            leaf=Path(item.filename).name
                            if leaf in needed:
                                require(item.file_size < 3_000_000_000,'Size limit')
                                with z.open(item) as stream:
                                    save(stream,'frames/musique_train.jsonl' if 'train' in leaf else 'musique-cpu-v1/'+leaf)
                elif k=='live':
                    with tarfile.open(base/'livesum.tgz','w:gz') as tar:
                        tar.add(p,arcname='LiveSum-main/data/train.json',recursive=False)
                else:
                    target={'fan':'fanout-dev/'+name,'fin':'frames/'+name,'tanq':'sources/tanq/dev.jsonl','burst':'traces/'+name}
                    with p.open('rb') as stream:save(stream,target.get(k,'sources/'+name))
        files={str(p.relative_to(base)):digest(p) for p in sorted(base.rglob('*')) if p.is_file()}
        (base/'inputs.json').write_text(json.dumps(dict(files=files,keys=keys,scope='local source inputs only'),indent=2))
        base.rename(dest)
    return files

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('keys',nargs='+',choices=[k for k,r in SPEC.items() if r['kind']=='source'])
    a=p.parse_args()
    print(json.dumps(stage(a.root,a.keys),indent=2))
