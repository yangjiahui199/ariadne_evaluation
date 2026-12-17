import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
tmp = V / 'tmp'
tmp.mkdir(exist_ok=True)
env = dict(os.environ, TMPDIR=str(tmp), GOCACHE=str(V / 'go-cache'), GOMODCACHE=str(V / 'go-mod-cache'), GOPROXY='off', GOSUMDB='off')
results = []
for n, snap in enumerate(inp['delivery_snapshots'][:7], 2):
    dst = V / 'snapshots' / snap['delivery_id']
    shutil.copytree(B / snap['path'], dst, dirs_exist_ok=True)
    cmd = [sys.executable, str(B / 'case_snapshot/evaluation/verify_round.py'), '--round', str(n)]
    start = time.time()
    result = subprocess.run(cmd, cwd=dst, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    log = V / f'round-{n}-probe.log'
    if log.exists():
        shutil.copy2(log, V / f'round-{n}-probe-initial.log')
    log.write_bytes(('command: ' + ' '.join(cmd) + '\ncwd: ' + str(dst) + '\nGOPROXY=off; dependencies copied from installed module cache\n').encode() + result.stdout + f'\nexit_code: {result.returncode}\n'.encode())
    results.append(dict(round=n, delivery_id=snap['delivery_id'], command=cmd, cwd=str(dst), exit_code=result.returncode, log=str(log.relative_to(B)), elapsed_seconds=time.time()-start))
    print(n, result.returncode, flush=True)
(V / 'probe-results.json').write_text(json.dumps(results, indent=2))
