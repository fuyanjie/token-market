# 买家批量训练与记忆实验调度
"""Rebuild buyer policies and paired memory interventions from Token Market records."""
import sys,os,subprocess,time,platform,json
from pathlib import Path
def run(root,out,workers,mode,pairs,seeds):
    import numpy,scipy
    if sys.platform!='linux':raise ValueError('Use Linux or WSL2 for training (fork).')
    if not 1<=workers<=8:raise ValueError('workers must be 1..8')
    out.mkdir(parents=True,exist_ok=False)
    (out/'tables').mkdir()
    (out/'models').mkdir()
    env=dict(os.environ,TM_RUN=str(out),TM_WORKERS=str(workers),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONHASHSEED='0')
    meta=dict(python=platform.python_version(),numpy=numpy.__version__,scipy=scipy.__version__,workers=workers,stages={})
    cmds=[['intervention',str(pairs),str(seeds)]] if mode=='memory' else [[k]for k in ['predictors','fore','risk','literature','score']]
    for name,*args in cmds:
        t=time.monotonic()
        subprocess.run([sys.executable,'-B',str(root/'retrain'/(name+'.py')),*args],cwd=out,env=env,check=True)
        meta['stages'][name]=time.monotonic()-t
        (out/'run.json').write_text(json.dumps(meta,indent=2))
    print(meta)
