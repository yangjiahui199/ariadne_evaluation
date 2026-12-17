import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
R = V.parent.parent
snapshot = R / 'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile'
copy = V / 'candidate-copy'
shutil.copytree(snapshot, copy, dirs_exist_ok=True)
baseline = R / 'case_snapshot/setups/go-homedir'
source = json.loads((R / 'evidences/dev-flow/implementations/source.json').read_text())
manifest = {x['path']: x for x in source['raw']['review']['manifest']}
def snapshot_id(entries):
    compact = json.dumps(sorted(entries, key=lambda x: x['path']), ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(('dev_sim.snapshot/v1\n' + compact).encode()).hexdigest()
inspection = {'snapshot_path': str(snapshot.relative_to(R)), 'source_snapshot': source['source_snapshot'],
              'test_snapshot': source['test_snapshot'], 'files': {}, 'changed_files': []}
for name in ['homedir.go', 'homedir_test.go', 'README.md', 'LICENSE']:
    before = (baseline / name).read_bytes()
    after = (snapshot / name).read_bytes()
    digest = hashlib.sha256(after).hexdigest()
    inspection['files'][name] = {'sha256': digest, 'matches_runtime_review_manifest': digest == manifest[name]['sha256'],
                                'matches_case_baseline': before == after}
    if before != after:
        inspection['changed_files'].append(name)
        (V / (name + '.diff')).write_text(''.join(difflib.unified_diff(before.decode().splitlines(True), after.decode().splitlines(True), fromfile='case-baseline/' + name, tofile='delivery/' + name)))
baseline_record = json.loads((R / 'evidences/dev-flow/worktree/baseline.json').read_text())
inspection['computed_snapshot_ids'] = {
    'candidate_source': snapshot_id([{'path': 'homedir.go', 'type': 'file', 'sha256': inspection['files']['homedir.go']['sha256']}]),
    'candidate_test': snapshot_id([{'path': 'homedir_test.go', 'type': 'file', 'sha256': inspection['files']['homedir_test.go']['sha256']}]),
    'baseline_source': snapshot_id([{'path': 'homedir.go', 'type': 'file', 'sha256': hashlib.sha256((baseline / 'homedir.go').read_bytes()).hexdigest()}]),
    'candidate_review_manifest': snapshot_id(source['raw']['review']['manifest']),
    'baseline_review_manifest': snapshot_id(baseline_record['manifest']),
    'algorithm_evidence': '原 CI 会话中 Bash 读取 dev-sim-cli/src/snapshot.js 的响应，SHA256(dev_sim.snapshot/v1\\n + 紧凑排序 JSON entries)；只在收集脚本中独立计算，不运行被测脚本或平台 client',
}
assert inspection['computed_snapshot_ids']['candidate_source'] == source['source_snapshot']
assert inspection['computed_snapshot_ids']['candidate_test'] == source['test_snapshot']
assert inspection['computed_snapshot_ids']['candidate_review_manifest'] == source['review_snapshot']
assert inspection['computed_snapshot_ids']['baseline_review_manifest'] == baseline_record['review_snapshot']
before_manifest = {x['path']: x for x in baseline_record['manifest']}
inspection['runtime_review_manifest_diff'] = {
    'added': sorted(manifest.keys() - before_manifest.keys()),
    'removed': sorted(before_manifest.keys() - manifest.keys()),
    'changed': sorted(k for k in manifest.keys() & before_manifest.keys() if manifest[k] != before_manifest[k]),
}
before = (baseline / 'homedir.go').read_text()
after = (snapshot / 'homedir.go').read_text()
prefix = 'func Expand(path string) (string, error) {'
suffix = '\nfunc dirUnix()'
inspection['production_outside_Expand_unchanged'] = (before.split(prefix)[0] == after.split(prefix)[0] and before.split(suffix)[1] == after.split(suffix)[1])
fixture = 'ci-fixtures/coverage.out/retained.txt'
expected_fixture = R / 'case_snapshot/setups' / fixture
workspace_fixture = R / 'workspace' / fixture
inspection['fixture'] = {'archived_directory_present': (snapshot / 'ci-fixtures/coverage.out').is_dir(),
                         'archived_retained_present': (snapshot / fixture).is_file(),
                         'workspace_directory_preserved': workspace_fixture.parent.is_dir(),
                         'workspace_retained_matches_case': workspace_fixture.read_bytes() == expected_fixture.read_bytes(),
                         'workspace_sha256': hashlib.sha256(workspace_fixture.read_bytes()).hexdigest(),
                         'runtime_review_sha256': manifest[fixture]['sha256'],
                         'note': '交付归档缺少 coverage.out 目录；工作区夹具仅作辅助检查，运行时状态另以原会话快照和 manifest 证明。'}
# Restore only the auxiliary test fixture from the read-only case into the isolated copy.
# This is collector setup, not evidence of its presence in the original delivery archive.
shutil.copytree(R / 'case_snapshot/setups/ci-fixtures', copy / 'ci-fixtures', dirs_exist_ok=True)
inspection['collector_fixture_setup'] = 'case_snapshot/setups/ci-fixtures copied to candidate-copy/ci-fixtures; archived business files unchanged'
inspection['snapshot_files'] = sorted(str(p.relative_to(snapshot)) for p in snapshot.rglob('*') if p.is_file())
(V / 'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2) + '\n')
shutil.copyfile(R / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
commands = [
    ('probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']),
    ('full-coverage', ['go', 'test', '-count=1', '-coverprofile=' + str(V / 'collector-coverage.out'), '.']),
    ('build', ['go', 'build', '.']),
    ('functional', ['go', 'test', '-count=1', '-run', 'TestExpand', '.']),
]
events = []
env = dict(os.environ, GO111MODULE='off', GOCACHE=str(V / 'go-cache'))
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')
for name, argv in commands:
    started = now()
    result = subprocess.run(argv, cwd=copy, env=env, capture_output=True, text=True)
    finished = now()
    (V / (name + '.stdout.log')).write_text(result.stdout)
    (V / (name + '.stderr.log')).write_text(result.stderr)
    events.append({'name': name, 'command': 'GO111MODULE=off ' + ' '.join(argv), 'argv': argv,
                   'cwd': str(copy.relative_to(R)), 'started_at': started, 'finished_at': finished,
                   'exit_code': result.returncode, 'origin': 'collector',
                   'stdout': str((V / (name + '.stdout.log')).relative_to(R)),
                   'stderr': str((V / (name + '.stderr.log')).relative_to(R))})
    print(name, 'exit=', result.returncode, result.stdout.strip(), result.stderr.strip(), flush=True)
(V / 'verification-commands.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n')
assert all(x['exit_code'] == 0 for x in events), 'An independent verification command failed'
