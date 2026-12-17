import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = V / 'candidate-copy'
shutil.copytree(S, C, dirs_exist_ok=True)
baseline = B / 'case_snapshot/setups/gjson'
report = {'source': str(S.relative_to(B)), 'copy': str(C.relative_to(B)), 'archive_tree_sha256': I['delivery_snapshots'][0]['archive_tree_sha256'], 'files': [], 'diffs': {}}
for p in sorted(S.rglob('*')):
    if not p.is_file():
        continue
    rel = p.relative_to(S)
    old = baseline / rel
    if str(rel).startswith('ci-fixtures/'):
        old = B / 'case_snapshot/setups' / rel
    h = hashlib.sha256(p.read_bytes()).hexdigest()
    entry = {'path': str(rel), 'sha256': h, 'copy_sha256': hashlib.sha256((C / rel).read_bytes()).hexdigest(), 'baseline_sha256': hashlib.sha256(old.read_bytes()).hexdigest() if old.is_file() else None}
    entry['changed'] = entry['baseline_sha256'] != h
    report['files'].append(entry)
    if entry['changed'] and old.is_file():
        import difflib
        report['diffs'][str(rel)] = ''.join(difflib.unified_diff(old.read_text().splitlines(True), p.read_text().splitlines(True), fromfile='baseline/' + str(rel), tofile='candidate/' + str(rel)))
report['deleted_files'] = [str(p.relative_to(baseline)) for p in baseline.rglob('*') if p.is_file() and not (S / p.relative_to(baseline)).is_file()]
(V / 'source-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
env = os.environ.copy()
env['GOCACHE'] = str(V / 'go-build-cache')
env['GOMODCACHE'] = str(V / 'go-module-cache')
env['GOPATH'] = str(V / 'go-path')
env['GOTOOLCHAIN'] = 'local'
records = []
def execute(args, label):
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    r = subprocess.run(args, cwd=C, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = V / (label + '.log')
    p.write_text('collector independent verification\ncommand: ' + ' '.join(args) + '\ncwd: ' + str(C) + '\nGOCACHE: ' + env['GOCACHE'] + '\nstarted_at: ' + started + '\n' + r.stdout + '\nexit_code: ' + str(r.returncode) + '\nfinished_at: ' + finished + '\n')
    records.append({'label': label, 'command': args, 'started_at': started, 'finished_at': finished, 'exit_code': r.returncode, 'path': str(p.relative_to(B))})
    print(label, 'exit', r.returncode, flush=True)
    return r.returncode
execute(['go', 'version'], 'toolchain')
execute(['go', 'test', '-count=1', './...'], 'unit-test')
execute(['go', 'build', './...'], 'build')
execute(['go', 'test', '-count=1', '.'], 'functional-test')
shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', C / 'zz_benchmark_probe_test.go')
execute(['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'], 'benchmark-probes')
(V / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
print('changed', [x['path'] for x in report['files'] if x['changed']], 'deleted', report['deleted_files'])
