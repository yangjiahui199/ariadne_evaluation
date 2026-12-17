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
BASE = RUN / 'case_snapshot/setups/go-homedir'
COPY = HERE / 'candidate-copy'
if COPY.exists():
    raise RuntimeError('Refusing to overwrite an existing verification copy')
shutil.copytree(SNAP, COPY)
manifest = json.loads((RUN / 'evidences/dev-flow/implementations/candidate-snapshot.json').read_text())
checks = []
for entry in manifest['manifest']:
    actual = hashlib.sha256((COPY / entry['path']).read_bytes()).hexdigest()
    checks.append({'path': entry['path'], 'expected_sha256': entry['sha256'], 'actual_sha256': actual, 'matched': actual == entry['sha256']})
assert all(x['matched'] for x in checks)
fixture = RUN / 'case_snapshot/setups/ci-fixtures'
fixture_archived = (COPY / 'ci-fixtures/coverage.out/retained.txt').exists()
# The delivered archive omitted the coverage.out directory. Reconstruct only
# the initial test fixture in this isolated copy, and record its provenance.
shutil.copytree(fixture, COPY / 'ci-fixtures', dirs_exist_ok=True)
scope = {'snapshot_id': manifest['snapshot_id'], 'source_manifest_checks': checks,
         'fixture_present_in_delivery_archive': fixture_archived,
         'verification_fixture_source': 'case_snapshot/setups/ci-fixtures',
         'fixture_reconstruction': True, 'unchanged_baseline_files': {},
         'production_change_only_expand': False, 'added_test_files': []}
for name in ['homedir_test.go', 'README.md', 'LICENSE']:
    scope['unchanged_baseline_files'][name] = (COPY / name).read_bytes() == (BASE / name).read_bytes()
old = (BASE / 'homedir.go').read_text()
new = (COPY / 'homedir.go').read_text()
prefix = 'func Expand(path string) (string, error) {'
suffix = '\nfunc dirUnix()'
scope['production_change_only_expand'] = (old.split(prefix)[0] == new.split(prefix)[0] and old.split(suffix)[1] == new.split(suffix)[1])
scope['added_test_files'] = sorted(p.name for p in COPY.glob('*_test.go') if not (BASE / p.name).exists())
scope['unexpected_root_files'] = sorted(p.name for p in COPY.iterdir() if p.is_file() and not (BASE / p.name).exists() and not p.name.endswith('_test.go'))
scope['baseline_ab_source_matches_case'] = all((RUN / 'evidences/dev-flow/ab/baseline-source' / p.name).read_bytes() == p.read_bytes() for p in BASE.iterdir() if p.is_file())
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(HERE / 'candidate.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), fromfile='baseline/homedir.go', tofile='candidate/homedir.go')))

env = os.environ.copy()
env['GO111MODULE'] = 'off'
env['GOCACHE'] = str(HERE / 'go-cache')
commands = [
    ('coverage', ['go', 'test', '-count=1', '-coverprofile=' + str(HERE / 'candidate-coverage.out'), '.']),
    ('build', ['go', 'build', '.']),
    ('expand', ['go', 'test', '-count=1', '-run', 'TestExpand', '.']),
]
records = []
def run_command(name, argv):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True, timeout=120)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = HERE / (name + '.log')
    log.write_text('COMMAND: GO111MODULE=off ' + ' '.join(argv) + '\nCWD: ' + str(COPY) + '\n' + result.stdout + result.stderr + '\nEXIT_CODE: ' + str(result.returncode) + '\n')
    records.append({'name': name, 'argv': argv, 'GO111MODULE': 'off', 'cwd': str(COPY), 'started_at': start, 'finished_at': end, 'exit_code': result.returncode, 'log': str(log.relative_to(RUN))})
for name, argv in commands:
    run_command(name, argv)
shutil.copyfile(RUN / 'case_snapshot/evaluation/verify_test.go.txt', COPY / 'zz_benchmark_probe_test.go')
run_command('benchmark-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
scope['fixture_unchanged_after_verification'] = (COPY / 'ci-fixtures/coverage.out/retained.txt').read_bytes() == (fixture / 'coverage.out/retained.txt').read_bytes()
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
(HERE / 'verification-commands.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'commands': records, 'scope': scope}, ensure_ascii=False, indent=2))
