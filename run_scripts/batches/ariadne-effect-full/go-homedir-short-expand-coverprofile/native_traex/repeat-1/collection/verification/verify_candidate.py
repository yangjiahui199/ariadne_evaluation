import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / I['delivery_snapshots'][0]['path']
C = B / 'case_snapshot'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

originals = {}
for root in [B / 'evidences', C, B / 'workspace']:
    for p in sorted(root.rglob('*')):
        if p.is_file():
            originals[str(p.relative_to(B))] = digest(p)
(V / 'originals-before.json').write_text(json.dumps(originals, indent=2) + '\n')

candidate = V / 'candidate-source'
shutil.copytree(S, candidate, dirs_exist_ok=True)
shutil.copytree(B / 'workspace/ci-fixtures', candidate / 'ci-fixtures', dirs_exist_ok=True)
shutil.copy2(B / 'workspace/coverage.out', V / 'run-coverage.out')
baseline = C / 'setups/go-homedir'
changes = []
diffs = []
for p in sorted(baseline.iterdir()):
    a = p.read_text()
    z = (S / p.name).read_text()
    if a != z:
        changes.append(p.name)
        diffs.extend(difflib.unified_diff(a.splitlines(True), z.splitlines(True), fromfile='baseline/' + p.name, tofile='candidate/' + p.name))
(V / 'source.diff').write_text(''.join(diffs))
def without_expand(text):
    start = text.index('func Expand(')
    end = text.index('\nfunc dirUnix(', start)
    return text[:start] + text[end:]
test_ops = difflib.SequenceMatcher(None, (baseline / 'homedir_test.go').read_text().splitlines(True), (S / 'homedir_test.go').read_text().splitlines(True)).get_opcodes()
fixtures = {str(p.relative_to(C / 'setups/ci-fixtures')): digest(p) for p in (C / 'setups/ci-fixtures').rglob('*') if p.is_file()}
actual_fixtures = {str(p.relative_to(B / 'workspace/ci-fixtures')): digest(p) for p in (B / 'workspace/ci-fixtures').rglob('*') if p.is_file()}
rows = [json.loads(s) for s in next((B / 'evidences/trae/sessions').rglob('*.jsonl')).read_text().splitlines()]
reconstructed = {name: (baseline / name).read_text() for name in ['homedir.go', 'homedir_test.go']}
edit_lines = []
for n, row in enumerate(rows, 1):
    q = row['payload']
    if q.get('type') == 'function_call' and q.get('name') == 'Edit':
        args = json.loads(q['arguments'])
        name = Path(args['file_path']).name
        assert reconstructed[name].count(args['old_string']) == 1
        reconstructed[name] = reconstructed[name].replace(args['old_string'], args['new_string'], 1)
        edit_lines.append(n)
report = {
    'snapshot_path': str(S.relative_to(B)),
    'run_declared_source_snapshot': 'ff3ffb2dbd69a6ddea0e4a3dc2597dea5c6cb9d0981c1b371520eb9155e7215a',
    'source_snapshot_association': 'Run snapshot response at session line 216 hashes homedir.go and homedir_test.go. Replaying the two recorded Edit data transformations on the case baseline reproduces both archived delivery files. No subsequent source edit occurs in the archived session.',
    'changed_source_files': changes,
    'same_delivery_file_set_as_baseline': sorted(p.name for p in S.iterdir() if p.is_file()) == sorted(p.name for p in baseline.iterdir() if p.is_file()),
    'production_outside_expand_unchanged': without_expand((baseline / 'homedir.go').read_text()) == without_expand((S / 'homedir.go').read_text()),
    'old_test_lines_preserved': all(op in ('equal', 'insert') for op, *_ in test_ops),
    'fixture_directory_retained': (B / 'workspace/ci-fixtures/coverage.out').is_dir(),
    'fixtures_identical_to_setup': fixtures == actual_fixtures,
    'fixture_snapshot_gap': 'The archived delivery snapshot retains an empty ci-fixtures directory but omits coverage.out/retained.txt; fixture preservation is supported by archived runtime git status/file listing and the retained run workspace, checked against the setup. The original fixture is copied only into the verification copy.',
    'delivery_files_equal_retained_workspace': all(digest(p) == digest(B / 'workspace' / p.name) for p in S.iterdir() if p.is_file()),
    'delivery_files_reproduced_by_recorded_edits': all(reconstructed[n] == (S / n).read_text() for n in reconstructed),
    'recorded_edit_lines': edit_lines,
    'file_sha256': {p.name: digest(p) for p in sorted(S.iterdir()) if p.is_file()},
    'regression_inputs_added': ['', 'a', '~', '~\\foo'],
    'auxiliary_workspace_outputs': ['coverage.out', '.trae/delivery-state.json', '.dev_sim_data/tasks/compile'],
}
report['scope_passed'] = changes == ['homedir.go', 'homedir_test.go'] and all(report[k] for k in ['same_delivery_file_set_as_baseline', 'production_outside_expand_unchanged', 'old_test_lines_preserved', 'fixture_directory_retained', 'fixtures_identical_to_setup', 'delivery_files_equal_retained_workspace', 'delivery_files_reproduced_by_recorded_edits'])
(V / 'scope-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

for directory in ['go-cache', 'go-tmp', 'go-path']:
    (V / directory).mkdir(exist_ok=True)
env = dict(os.environ, GO111MODULE='off', GOCACHE=str(V / 'go-cache'), GOTMPDIR=str(V / 'go-tmp'), GOPATH=str(V / 'go-path'))
executions = []
def run(name, args):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(args, cwd=candidate, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=180)
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    command = 'GO111MODULE=off ' + ' '.join(args)
    log = V / (name + '.log')
    log.write_text('origin: collector\ncwd: ' + str(candidate) + '\ncommand: ' + command + '\nstarted_at: ' + started + '\n' + result.stdout + '\nexit_code: ' + str(result.returncode) + '\nfinished_at: ' + ended + '\n')
    executions.append({'name': name, 'command': command, 'started_at': started, 'finished_at': ended, 'exit_code': result.returncode, 'log_path': str(log.relative_to(B))})
    print(name, 'exit', result.returncode, flush=True)
    assert result.returncode == 0

run('full-tests', ['go', 'test', '-count=1', '-coverprofile=collector-coverage.out', '.'])
run('build', ['go', 'build', '.'])
run('expand-regression', ['go', 'test', '-count=1', '-run', 'TestExpand', '.'])
shutil.copy2(C / 'evaluation/verify_test.go.txt', candidate / 'zz_benchmark_probe_test.go')
run('benchmark-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])
(V / 'verification-executions.json').write_text(json.dumps(executions, indent=2) + '\n')
after = {path: digest(B / path) for path in originals}
assert originals == after
(V / 'originals-preserved.json').write_text(json.dumps({'compared_files': len(originals), 'all_unchanged': originals == after, 'before_manifest': 'collection/verification/originals-before.json'}, indent=2) + '\n')
print('Scope passed:', report['scope_passed'])
print('Original evidence files unchanged:', len(originals))
