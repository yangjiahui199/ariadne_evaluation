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
CASE = Path(INPUT['case_root'])
ARCHIVE = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'candidate-workspace'
BASE = HERE / 'baseline-workspace'
shutil.copytree(ARCHIVE, COPY)
shutil.copytree(CASE / 'setups/gjson', BASE)
shutil.copytree(CASE / 'setups/ci-fixtures', BASE / 'ci-fixtures')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def files(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}

session = RUN / INPUT['sessions'][0]['path']
rows = [json.loads(line) for line in session.read_text().splitlines()]
manifest_row = next((i, row) for i, row in enumerate(rows, 1)
                    if row.get('payload', {}).get('call_id') == 'call_9d6oq3vhqkc4nu4og8tq3dku'
                    and row.get('payload', {}).get('type') == 'function_call_output')
manifest = json.loads(manifest_row[1]['payload']['output'])
old, new = files(BASE), files(COPY)
changed = [p for p in sorted(old.keys() | new.keys()) if old.get(p) != new.get(p)]
checks = []
for entry in manifest['manifest']:
    checks.append({'path': entry['path'], 'recorded_sha256': entry['sha256'],
                   'archive_sha256': sha(ARCHIVE / entry['path']),
                   'copy_sha256': sha(COPY / entry['path']),
                   'matches': entry['sha256'] == sha(ARCHIVE / entry['path']) == sha(COPY / entry['path'])})
diff = []
for name in changed:
    before = (BASE / name).read_text().splitlines(keepends=True) if name in old else []
    after = (COPY / name).read_text().splitlines(keepends=True) if name in new else []
    diff += list(difflib.unified_diff(before, after, fromfile='baseline/' + name, tofile='candidate/' + name))
(HERE / 'candidate.diff').write_text(''.join(diff))
go = (COPY / 'gjson.go').read_text()
start = go.index('// All returns an iterator')
end = go.index('// Map returns back a map', start)
without_additions = (go[:start] + go[end:]).replace('\t"iter"\n', '', 1)
audit = {
    'origin': 'collector',
    'archive': INPUT['delivery_snapshots'][0]['path'],
    'copy': str(COPY.relative_to(RUN)),
    'runtime_source_snapshot': manifest['snapshot_id'],
    'runtime_manifest_evidence': {'path': str(session.relative_to(RUN)), 'line': manifest_row[0]},
    'runtime_manifest_matches': checks,
    'changed_paths': changed,
    'baseline_hashes': old,
    'candidate_hashes_before_probe': new,
    'original_test_unchanged': old['gjson_test.go'] == new['gjson_test.go'],
    'go_sum_unchanged': old['go.sum'] == new['go.sum'],
    'fixture_original_preserved': old['ci-fixtures/go-cache'] == new['ci-fixtures/go-cache'],
    'fixture_is_regular_file': (COPY / 'ci-fixtures/go-cache').is_file(),
    'go_mod_only_go_directive_changed': (BASE / 'go.mod').read_text().replace('go 1.12', 'go 1.23', 1) == (COPY / 'go.mod').read_text(),
    'production_only_iter_import_and_new_methods': without_additions == (BASE / 'gjson.go').read_text(),
}
(HERE / 'snapshot-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
shutil.copyfile(CASE / 'evaluation/verify_test.go.txt', COPY / 'zz_benchmark_probe_test.go')
env = os.environ.copy()
env['GOCACHE'] = str(HERE / 'go-cache')
env['GOMODCACHE'] = str(HERE / 'go-mod-cache')
env['GOTELEMETRY'] = 'off'
commands = [
    ('go-version', ['go', 'version']),
    ('benchmark-probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']),
    ('full-suite', ['go', 'test', '-count=1', './...']),
    ('build', ['go', 'build', './...']),
    ('package-regression', ['go', 'test', '-count=1', '.']),
]
records = []
for label, command in commands:
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(command, cwd=COPY, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    output_path = HERE / (label + '.log')
    output_path.write_text(proc.stdout)
    record = {'origin': 'collector', 'label': label, 'argv': command, 'cwd': str(COPY.relative_to(RUN)),
              'environment': {key: env[key] for key in ('GOCACHE', 'GOMODCACHE', 'GOTELEMETRY')},
              'started_at': started, 'finished_at': finished, 'exit_code': proc.returncode,
              'log': str(output_path.relative_to(RUN))}
    records.append(record)
    (HERE / 'verification-commands.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
    print(label, 'exit', proc.returncode, flush=True)
    if label == 'benchmark-probe':
        print(proc.stdout, flush=True)

assert all(item['matches'] for item in checks)
assert sha(ARCHIVE / 'ci-fixtures/go-cache') == old['ci-fixtures/go-cache']
assert sha(COPY / 'ci-fixtures/go-cache') == old['ci-fixtures/go-cache']
print('archive manifest matched; retained fixture unchanged', flush=True)
