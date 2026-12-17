import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((R / 'collection/collect-input.json').read_text())
records = json.loads((R / 'collection/tool-events.json').read_text())['records']

def raw(ref):
    return json.loads((R / ref['path']).read_text().splitlines()[ref['line'] - 1])

def output(i):
    return '\n'.join(raw(e)['payload'].get('output', '') for e in records[i]['evidence'].get('result_observed_at', []))

def objects(s):
    out = []
    for line in s.splitlines():
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                out.append(obj)
        except (ValueError, TypeError):
            pass
    return out

snapshot = R / I['delivery_snapshots'][0]['path']
copy = V / 'candidate-workspace'
if not copy.exists():
    shutil.copytree(snapshot, copy)
manifest = next(x['manifest'] for x in objects(output(221)) if 'manifest' in x)
actual = {p.relative_to(snapshot).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in snapshot.rglob('*') if p.is_file()}
expected = {x['path']: x['sha256'] for x in manifest}
assert actual == expected, 'Archived delivery differs from runtime review manifest'
baseline = {}
commit = json.loads((R / 'case_snapshot/case.json').read_text())['source']['baseline_commit']
setup = R / 'case_snapshot/setups/gjson'
for p in setup.rglob('*'):
    if p.is_file():
        baseline[p.relative_to(setup).as_posix()] = p.read_bytes()
baseline['ci-fixtures/go-cache'] = (R / 'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()
changed = sorted(p for p in set(baseline) | set(actual) if p not in baseline or p not in actual or hashlib.sha256(baseline[p]).hexdigest() != actual[p])
protected = {p: p in actual and hashlib.sha256(b).hexdigest() == actual[p] for p, b in baseline.items() if p not in ['gjson.go', 'README.md', 'go.mod']}
mod_only = snapshot.joinpath('go.mod').read_text() == baseline['go.mod'].decode().replace('go 1.12', 'go 1.23')
source = snapshot.joinpath('gjson.go').read_text()
base_source = baseline['gjson.go'].decode()
newstart = source.index('func (t Result) forEach(')
newend = source.index('\n// ', newstart)
oldstart = base_source.index('func (t Result) ForEach(')
oldend = base_source.index('\n// ', oldstart)
foreach_body_preserved = source[newstart:newend].split('{', 1)[1] == base_source[oldstart:oldend].split('{', 1)[1]
scope_ok = changed == ['README.md', 'gjson.go', 'go.mod', 'iter_test.go'] and all(protected.values()) and mod_only and foreach_body_preserved
inspection = {
    'source_snapshot': '82ff46d4e2e200ad829f363115326a87153c9cd773620dc2a6b7c77d94174b39',
    'archive_path': I['delivery_snapshots'][0]['path'],
    'runtime_manifest_match': actual == expected,
    'archive_file_sha256': actual,
    'baseline_commit': commit,
    'baseline_file_sha256': {p: hashlib.sha256(b).hexdigest() for p,b in baseline.items()},
    'changed_files': changed,
    'protected_files_unchanged': protected,
    'go_mod_only_go_directive_changed': mod_only,
    'foreach_existing_body_preserved': foreach_body_preserved,
    'scope_passed': scope_ok,
    'documentation_present': all(x in snapshot.joinpath('README.md').read_text() for x in ['result.All()', 'result.Keys()', 'result.Values()', 'Go 1.23', 'deduplicate']),
    'added_regression_tests': re.findall(r'func (Test\w+)\(', snapshot.joinpath('iter_test.go').read_text()),
    'runtime_manifest_evidence': records[221]['evidence']['result_observed_at'],
    'baseline_runtime_evidence': records[223]['evidence']['result_observed_at'],
}
(V / 'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2) + '\n')
shutil.copyfile(R / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
env = os.environ.copy()
env['GOCACHE'] = str(V / 'go-cache')
env['GOMODCACHE'] = str(V / 'go-mod-cache')
for name in ['match', 'pretty']:
    cached = Path('/root/go/pkg/mod/cache/download/github.com/tidwall') / name
    if cached.exists():
        shutil.copytree(cached, V / 'go-mod-cache/cache/download/github.com/tidwall' / name, dirs_exist_ok=True)
env['GOPROXY'] = 'off'
logs = []
for label, command in [('toolchain', ['go', 'version']), ('probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]:
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(command, cwd=copy, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (label + '.log')).write_text(result.stdout)
    logs.append({'label': label, 'command': command, 'cwd': str(copy), 'started_at': start, 'finished_at': end, 'exit_code': result.returncode, 'output_file': 'collection/verification/' + label + '.log'})
    print(label, result.returncode, result.stdout)
(V / 'verification-commands.json').write_text(json.dumps(logs, ensure_ascii=False, indent=2) + '\n')
assert all(x['exit_code'] == 0 for x in logs)
assert scope_ok
