import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = V / 'candidate-copy'
shutil.copytree(S, C)

def run(label, args, cwd=C, env=None):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finish = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / (label + '.log')
    log.write_text(json.dumps(dict(command=args, cwd=str(cwd), started_at=start, finished_at=finish, exit_code=p.returncode), ensure_ascii=False) + '\n' + p.stdout)
    return p

# All commands operate on the independent copy. Snapshot commands are local,
# read-only content hashing and never create or query platform tasks.
snapshots = {}
for label, paths in [('source', ['src']), ('test', ['tests']), ('review', ['.'])]:
    p = run('snapshot-' + label, ['dev_sim', 'snapshot', *paths, '--project-root', str(C), '--manifest', '--json'])
    if p.returncode == 0:
        snapshots[label] = json.loads(p.stdout)
(V / 'snapshot-check.json').write_text(json.dumps(snapshots, indent=2))

baseline = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())
old = {e['path']: e for e in baseline['manifest']}
new = {e['path']: e for e in snapshots['review']['manifest']}
scope = dict(added=sorted(new.keys() - old.keys()), removed=sorted(old.keys() - new.keys()),
             changed=sorted(k for k in old.keys() & new.keys() if old[k] != new[k]))
setup = B / 'case_snapshot/setups/packaging'
setup_mismatch = []
for key, entry in old.items():
    p = setup / key
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != entry['sha256']:
        setup_mismatch.append(key)
scope['baseline_vs_case_setup_mismatches'] = setup_mismatch
scope['candidate_source_matches_runtime'] = snapshots['source']['snapshot_id'] == '16fbda80eff489110ab3125e1638f0fa7fb77d2cb908e3b8c2eb155ad331422c'
scope['candidate_test_matches_runtime'] = snapshots['test']['snapshot_id'] == '0bb190feb26f0ab2ed0a31e5ebdcb33fe0f6ed958fc7283ee8cd929dbb38f35b'
scope['candidate_review_matches_runtime'] = snapshots['review']['snapshot_id'] == '9a499047849edc0abe18b12e2e7185f8eae88e4fe08024cfc45994a8d75af16a'
(V / 'scope-check.json').write_text(json.dumps(scope, indent=2))
run('case-probe', [sys.executable, str(B / 'case_snapshot/evaluation/verify.py')])
deps = V / 'test-deps'
run('test-deps-install', [sys.executable, '-m', 'pip', 'install', '--target', str(deps), 'pytest>=9,<10'])
env = os.environ.copy()
env['PYTHONPATH'] = str(C / 'src') + ':' + str(deps)
run('requirements-pytest', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py'], env=env)
run('compileall', [sys.executable, '-m', 'compileall', '-q', 'src/packaging'])
run('requirements-markers-pytest', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py', 'tests/test_markers.py'], env=env)
print(json.dumps(scope, indent=2))
print((V / 'case-probe.log').read_text())
for label in ['requirements-pytest', 'compileall', 'requirements-markers-pytest']:
    lines = (V / (label + '.log')).read_text().splitlines()
    print(label, lines[0], lines[-1])
