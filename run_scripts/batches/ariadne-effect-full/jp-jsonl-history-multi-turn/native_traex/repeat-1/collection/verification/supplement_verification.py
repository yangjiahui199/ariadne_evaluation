import json
import os
from pathlib import Path
import subprocess

V = Path(__file__).resolve().parent
B = V.parents[1]
env = dict(os.environ, TMPDIR=str(V/'tmp'), GOCACHE=str(V/'go-cache'), GOMODCACHE=str(V/'go-mod-cache'), GOPROXY='off', GOSUMDB='off')
for delivery in ['record-byte-limit', 'cumulative-audit']:
    cwd = V/'snapshots'/delivery
    binary = cwd/'collector-jp'
    subprocess.run(['go','build','-o',str(binary),'.'],cwd=cwd,env=env,check=True,timeout=120)
    records = []
    for limit in [1048576]:
        for size in [limit, limit+1]:
            for ending in [b'\n', b'\r\n', b'']:
                data = b'"'+b'x'*(size-2)+b'"'+ending
                r = subprocess.run([str(binary),'--jsonl','length(@)'],input=data,capture_output=True,timeout=10)
                expected_code = 0 if size==limit else 2
                expected_out = str(size-2).encode()+b'\n' if size==limit else b''
                records.append(dict(size=size,ending=repr(ending),exit_code=r.returncode,stdout=r.stdout.decode(),stderr=r.stderr.decode(),passed=r.returncode==expected_code and r.stdout==expected_out))
    (V/f'{delivery}-default-boundary.log').write_text(json.dumps(dict(command=[str(binary),'--jsonl','length(@)'],declared_limit=1048576,results=records,exit_code=0 if all(r['passed'] for r in records) else 1),ensure_ascii=False,indent=2))
    print(delivery,all(r['passed'] for r in records),flush=True)
for delivery,cmd in [('stream-regression',['go','test','-count=1','-run','TestJSONLSubprocess','-v','./...'])]:
    r=subprocess.run(cmd,cwd=V/'snapshots'/delivery,env=env,capture_output=True,timeout=120)
    (V/f'{delivery}-subprocess.log').write_bytes(('command: '+' '.join(cmd)+'\n').encode()+r.stdout+r.stderr+f'\nexit_code: {r.returncode}\n'.encode())
    print(delivery,r.returncode,flush=True)
