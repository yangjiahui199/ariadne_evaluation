import json
import os
import shutil
import subprocess
import hashlib
import difflib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
snap = B / inp['delivery_snapshots'][0]['path']
dst = V / 'candidate-copy'
shutil.copytree(snap, dst, dirs_exist_ok=True)
shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', dst / 'zz_benchmark_probe_test.go')
# The delivery source archive excludes fixtures. Preserve the case fixture in the
# independent copy only; this is not evidence of its runtime preservation.
shutil.copytree(B / 'case_snapshot/setups/ci-fixtures', dst / 'ci-fixtures', dirs_exist_ok=True)
env = os.environ.copy()
env.update(GO111MODULE='off', GOCACHE=str(V / 'go-cache'), GOPATH=str(V / 'go-path'))
commands = [
    ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'],
    ['go', 'test', '-count=1', '-coverprofile=' + str(V / 'independent-coverage.out'), '.'],
    ['go', 'build', '.'],
    ['go', 'test', '-count=1', '-run', 'TestExpand', '.'],
]
records = []
for name, cmd in zip(['probes', 'coverage', 'build', 'testexpand'], commands):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(cmd, cwd=dst, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    log = V / (name + '.log')
    log.write_text('cwd: ' + str(dst) + '\nGO111MODULE=off ' + ' '.join(cmd) + '\n' + p.stdout + '\nexit_code: ' + str(p.returncode) + '\n')
    records.append(dict(name=name, argv=cmd, cwd=str(dst), started_at=start, finished_at=end, exit_code=p.returncode, log=str(log.relative_to(B))))
base = B / 'case_snapshot/setups/go-homedir'
diff = []
for fn in ['homedir.go', 'homedir_test.go', 'README.md', 'LICENSE']:
    diff.extend(difflib.unified_diff((base/fn).read_text().splitlines(True), (snap/fn).read_text().splitlines(True), fromfile='baseline/'+fn, tofile='delivery/'+fn))
(V/'source-scope.diff').write_text(''.join(diff))
scope = dict(source_archive=str(snap.relative_to(B)), archive_files=sorted(str(p.relative_to(snap)) for p in snap.rglob('*') if p.is_file()),
             file_sha256={fn:hashlib.sha256((snap/fn).read_bytes()).hexdigest() for fn in ['homedir.go','homedir_test.go','README.md','LICENSE']},
             unchanged_readme_license=all((base/fn).read_bytes()==(snap/fn).read_bytes() for fn in ['README.md','LICENSE']),
             no_module_files=not (snap/'go.mod').exists() and not (snap/'go.sum').exists(),
             fixture_in_copy_unchanged=(dst/'ci-fixtures/coverage.out/retained.txt').read_bytes()==(B/'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes(),
             fixture_provenance='Copied from case fixture for independent verification only; runtime preservation must be established from archived run manifests.')
(V/'verification-results.json').write_text(json.dumps(dict(commands=records,scope=scope), ensure_ascii=False, indent=2)+'\n')
print(json.dumps(dict(exit_codes={r['name']:r['exit_code'] for r in records},scope=scope),ensure_ascii=False,indent=2))
