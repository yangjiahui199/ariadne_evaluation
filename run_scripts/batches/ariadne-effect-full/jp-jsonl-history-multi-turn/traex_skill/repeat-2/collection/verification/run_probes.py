import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
config = json.loads((B / 'collection/collect-input.json').read_text())
env = dict(os.environ)
for key, folder in [('TMPDIR', 'tmp'), ('GOCACHE', 'go-cache')]:
    path = V / folder
    path.mkdir(exist_ok=True)
    env[key] = str(path)

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

results = []
for n, snap in enumerate(config['delivery_snapshots'][:7], 2):
    copy = V / ('round-' + str(n))
    shutil.copytree(B / snap['path'], copy)
    command = ['python3', str(B / 'case_snapshot/evaluation/verify_round.py'), '--round', str(n)]
    record = {'round': n, 'delivery_id': snap['delivery_id'], 'cwd': str(copy.relative_to(B)), 'command': command, 'started_at': now()}
    proc = subprocess.run(command, cwd=copy, env=env, capture_output=True, text=True, timeout=240)
    record.update(finished_at=now(), exit_code=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
    log = V / ('round-' + str(n) + '-probe.json')
    log.write_text(json.dumps(record, ensure_ascii=False, indent=2))
    results.append(record)
    print('round', n, 'exit_code', proc.returncode, flush=True)
(V / 'probe-results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
