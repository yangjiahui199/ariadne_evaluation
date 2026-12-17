import datetime
import difflib
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
S = B / INPUT['delivery_snapshots'][0]['path']
BASELINE = B / 'case_snapshot/setups/pflag'
COPY = V / 'candidate-copy'

def manifest(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

before = manifest(S)
shutil.copytree(S, COPY)
assert manifest(COPY) == before
baseline = manifest(BASELINE)
changes = []
for name in sorted(set(before) | set(baseline)):
    if before.get(name) != baseline.get(name):
        changes.append({'path': name, 'change': 'added' if name not in baseline else 'deleted' if name not in before else 'modified',
                        'baseline_sha256': baseline.get(name), 'candidate_sha256': before.get(name)})
scope = {'source_snapshot_path': INPUT['delivery_snapshots'][0]['path'],
         'archive_tree_sha256': INPUT['delivery_snapshots'][0]['archive_tree_sha256'],
         'copy_matches_archive': True, 'changes': changes,
         'protected_files_unchanged': all(x['path'] == 'ipnet_slice.go' or (x['change'] == 'added' and x['path'].endswith('_test.go')) for x in changes),
         'candidate_manifest': before, 'baseline_manifest': baseline}
(V / 'scope-inspection.json').write_text(json.dumps(scope, ensure_ascii=False, indent=2) + '\n')
diff = ''.join(difflib.unified_diff((BASELINE / 'ipnet_slice.go').read_text().splitlines(True), (S / 'ipnet_slice.go').read_text().splitlines(True), fromfile='baseline/ipnet_slice.go', tofile='candidate/ipnet_slice.go'))
(V / 'candidate.diff').write_text(diff)

env = dict(os.environ, GOCACHE=str(V / 'go-cache'), GOPATH=str(V / 'go-path'),
           GOTMPDIR=str(V / 'go-tmp'), GOPROXY='off', GOTOOLCHAIN='local')
(V / 'go-tmp').mkdir()
records = []
commands = [('full-regression', ['go', 'test', '-count=1', './...']),
            ('local-build', ['go', 'build', './...']),
            ('ipnet-regression', ['go', 'test', '-count=1', '-run', 'IPNet', '.']),
            ('benchmark-probes', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]
for name, command in commands:
    if name == 'benchmark-probes':
        shutil.copyfile(B / 'case_snapshot/evaluation/verify_test.go.txt', COPY / 'zz_benchmark_probe_test.go')
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(command, cwd=COPY, env=env, text=True, capture_output=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (name + '.log')).write_text('COMMAND: ' + ' '.join(command) + '\nCWD: collection/verification/candidate-copy\nORIGIN: collector\nSTART: ' + start + '\n' + result.stdout + result.stderr + '\nEXIT_CODE: ' + str(result.returncode) + '\nEND: ' + end + '\n')
    record = {'name': name, 'command': command, 'cwd': 'collection/verification/candidate-copy', 'origin': 'collector',
              'started_at': start, 'finished_at': end, 'exit_code': result.returncode,
              'log': 'collection/verification/' + name + '.log'}
    records.append(record)
    print(name, 'exit_code', result.returncode, flush=True)
    (V / 'verification-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
assert manifest(S) == before, 'Original archive changed'
