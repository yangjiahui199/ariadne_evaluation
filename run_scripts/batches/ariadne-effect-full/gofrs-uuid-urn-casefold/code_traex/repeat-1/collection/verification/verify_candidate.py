import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SNAP = RUN / INPUT['delivery_snapshots'][0]['path']
BASE = RUN / 'case_snapshot/setups/uuid'
COPY = HERE / 'candidate_copy'
if not COPY.exists():
    shutil.copytree(SNAP, COPY)
if (COPY/'zz_benchmark_probe_test.go').exists():
    (COPY/'zz_benchmark_probe_test.go').unlink()
calls = json.loads((HERE / 'session_calls.json').read_text())
review_output = calls[131]['result'][1]['payload']['output']
review = next(json.loads(line) for line in review_output.splitlines() if line.startswith('{') and 'manifest' in line)
manifest_checks = []
for entry in review['manifest']:
    p = SNAP / entry['path']
    actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    manifest_checks.append({'path': entry['path'], 'expected_sha256': entry['sha256'], 'actual_sha256': actual, 'matches': actual == entry['sha256']})
def tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
before, after = tree(BASE), tree(SNAP)
scope = {
    'snapshot_path': INPUT['delivery_snapshots'][0]['path'],
    'declared_source_snapshot': json.loads((RUN / 'evidences/dev-flow/ci-tests/ci.json').read_text())['source_snapshot'],
    'runtime_review_snapshot': review['snapshot_id'],
    'runtime_manifest_evidence': {'path': calls[131]['path'], 'line': calls[131]['result'][0]},
    'manifest_checks': manifest_checks,
    'all_runtime_manifest_files_match': all(e['matches'] for e in manifest_checks),
    'added': sorted(after.keys() - before.keys()),
    'deleted': sorted(before.keys() - after.keys()),
    'modified': sorted(k for k in before.keys() & after.keys() if before[k] != after[k]),
}
(HERE / 'scope_inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
diff = ''.join(difflib.unified_diff((BASE/'codec.go').read_text().splitlines(True), (SNAP/'codec.go').read_text().splitlines(True), fromfile='baseline/codec.go', tofile='delivery/codec.go'))
(HERE / 'candidate_changes.diff').write_text(diff)
env = os.environ.copy()
env.update(GOTOOLCHAIN='go1.25.0', GOCACHE=str(HERE/'go-cache'), GOPATH=str(HERE/'go-path'), GOMODCACHE=str(HERE/'go-path/pkg/mod'))
env['PATH'] = '/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin:' + env['PATH']
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
results = []
commands = [('local_unit_test', ['go','test','-count=1','./...']), ('local_build', ['go','build','./...']), ('local_functional_test', ['go','test','-count=1','-run','FromString|Unmarshal|Parse','.']), ('benchmark_probe', ['go','test','-count=1','-v','-run','^TestBenchmark','.'])]
for name, args in commands:
    if name == 'benchmark_probe':
        shutil.copyfile(RUN/'case_snapshot/evaluation/verify_test.go.txt', COPY/'zz_benchmark_probe_test.go')
    started = now()
    completed = subprocess.run(args, cwd=COPY, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = now()
    (HERE/(name+'.log')).write_text('GOTOOLCHAIN=go1.25.0 ' + ' '.join(args) + '\n' + completed.stdout + '\nexit_code=' + str(completed.returncode) + '\n')
    result = {'name':name,'argv':args,'environment':{'GOTOOLCHAIN':'go1.25.0'},'cwd':'collection/verification/candidate_copy','started_at':started,'finished_at':finished,'exit_code':completed.returncode,'log_path':'collection/verification/'+name+'.log','origin':'collector'}
    results.append(result)
    (HERE/'verification_results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
    print(name, 'exit_code='+str(completed.returncode), flush=True)
print(json.dumps(scope, ensure_ascii=False), flush=True)
