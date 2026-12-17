import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

V = Path(__file__).resolve().parent
B = V.parents[1]
entry = json.loads((B / 'collection/collect-input.json').read_text())
probe = B / 'case_snapshot/evaluation/verify_round.py'
env = dict(os.environ, TMPDIR=str(V / 'tmp'), GOCACHE=str(V / 'go-cache'))
(V / 'tmp').mkdir(exist_ok=True)
results = []
for n, snapshot in enumerate(entry['delivery_snapshots'][:7], 2):
    dest = V / ('round-%02d' % n)
    shutil.copytree(B / snapshot['path'], dest)
    command = ['python3', str(probe), '--round', str(n)]
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(command, cwd=dest, env=env, capture_output=True, text=True, timeout=180)
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / ('round-%02d-probe.log' % n)
    log.write_text('command: ' + json.dumps(command) + '\ncwd: ' + str(dest) + '\norigin: collector\nstarted_at: ' + started + '\n' + p.stdout + p.stderr + '\nexit_code: ' + str(p.returncode) + '\nfinished_at: ' + finished + '\n')
    results.append(dict(round=n, delivery_id=snapshot['delivery_id'], command=command, cwd=str(dest), exit_code=p.returncode, log=str(log.relative_to(B)), started_at=started, finished_at=finished))
    print('round', n, 'exit_code', p.returncode, flush=True)
    (V / 'probe-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
