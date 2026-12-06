"""Run the five frozen, stateless buyers behind a macOS file-access boundary."""
import inspect
import json
import subprocess
import sys
from contextlib import contextmanager

WORKER = '''
import ctypes, json, sys
from typing import NamedTuple
lib = ctypes.CDLL('/usr/lib/libsandbox.dylib')
err = ctypes.c_char_p()
profile=b'(version 1)(allow default)(deny file-read* file-write* network* process-exec process-fork)'
if lib.sandbox_init(profile,0,ctypes.byref(err)):
    raise RuntimeError(err.value)
for path in json.loads(sys.stdin.readline()):
    try:
        open(path,'rb')
    except PermissionError:
        continue
    raise RuntimeError('File isolation failed')
print("ready", flush=True)
'''
LOOP = '''
for line in sys.stdin:
    rule, data = json.loads(line)
    data['offers']=tuple(Offer(**o) for o in data['offers'])
    data['receipts']=tuple(Receipt(**r) for r in data['receipts'])
    view=View(**data)
    choice=choose(view,rule)
    print(json.dumps(None if choice is None else view.offers.index(choice)),flush=True)
'''

@contextmanager
def isolated(board,payload,paths):
    source=WORKER+'\n'.join(inspect.getsource(obj) for obj in
                             (board.Offer,board.Receipt,board.View,board.choose))+LOOP
    with subprocess.Popen([sys.executable,'-I','-S','-c',source],cwd='/',
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
        def exchange(value):
            print(json.dumps(value),file=proc.stdin,flush=True)
            return proc.stdout.readline().strip()
        try:
            if exchange([str(p.resolve(strict=True)) for p in paths])!='ready':
                raise RuntimeError('Cannot start isolated buyer')
            def decide(view,rule):
                index=json.loads(exchange((rule,payload(view))))
                if index is None:return None
                if type(index)!=int or not 0<=index<len(view.offers):
                    raise ValueError('Invalid buyer choice')
                return view.offers[index]
            yield decide
        finally:
            proc.stdin.close()
