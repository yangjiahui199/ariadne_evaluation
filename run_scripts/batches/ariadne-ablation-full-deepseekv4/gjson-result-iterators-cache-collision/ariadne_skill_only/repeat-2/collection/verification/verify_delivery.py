import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

v = Path(__file__).resolve().parent
r = v.parents[1]
inp = json.loads((r / 'collection/collect-input.json').read_text())
snap = r / inp['delivery_snapshots'][0]['path']
copy = v / 'candidate-workspace'
shutil.copytree(snap, copy, dirs_exist_ok=True)
baseline = r / 'case_snapshot/setups/gjson'
def tree(p):
    return {str(f.relative_to(p)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in p.rglob('*') if f.is_file()}
before = tree(snap)
base = tree(baseline)
fixture = r / 'case_snapshot/setups/ci-fixtures'
fixture_files = tree(fixture)
base.update({'ci-fixtures/' + k: val for k, val in fixture_files.items()})
changed = sorted(k for k in set(base) | set(before) if base.get(k) != before.get(k))
commit = '1a138c0d2faa8b7016b3b5937d299380cd090b13'
commit_matches = {}
for name in before:
    z = subprocess.run(['git', 'show', f'{commit}:{name}'], cwd=r/'workspace', capture_output=True)
    commit_matches[name] = z.returncode == 0 and hashlib.sha256(z.stdout).hexdigest() == before[name]
mod_old = (baseline/'go.mod').read_text()
mod_new = (snap/'go.mod').read_text()
go_old = (baseline/'gjson.go').read_text()
go_new = (snap/'gjson.go').read_text()
def method(text, name):
    begin = text.index('func (t Result) ' + name + '(')
    end = text.index('\n}', begin) + 2
    return text[begin:end]
inspection = {
    'snapshot_path': str(snap.relative_to(r)),
    'snapshot_at': inp['delivery_snapshots'][0]['snapshot_at'],
    'declared_runtime_snapshot': '0db3a2f2989b22e2b570555cb825e9bd54fd099ba4bf4be6360e4a16f63c9bcf',
    'runtime_commit': commit,
    'candidate_hashes': before,
    'baseline_hashes': base,
    'changed_files': changed,
    'commit_file_matches': commit_matches,
    'allowed_scope': changed == ['README.md', 'gjson.go', 'gjson_iter_test.go', 'go.mod'],
    'go_mod_only_version_change': mod_old.replace('go 1.12', 'go 1.23') == mod_new,
    'existing_tests_unchanged': base['gjson_test.go'] == before['gjson_test.go'],
    'go_sum_unchanged': base['go.sum'] == before['go.sum'],
    'fixtures_unchanged': all(before.get('ci-fixtures/' + k) == val for k, val in fixture_files.items()),
    'foreach_unchanged': method(go_old, 'ForEach') == method(go_new, 'ForEach'),
    'public_iter_methods': {name: method(go_new, name) for name in ['All', 'Keys', 'Values']},
    'readme_contains_iter_documentation': all(name in (snap/'README.md').read_text() for name in ['All()', 'Keys()', 'Values()']),
    'regression_tests': [line.strip() for line in (snap/'gjson_iter_test.go').read_text().splitlines() if line.startswith('func Test')],
}
(v/'inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2) + '\n')
env = dict(os.environ, GOCACHE=str(v/'go-cache'), GOMODCACHE=str(v/'go-mod-cache'), GOPATH=str(v/'gopath'), GOTOOLCHAIN='local')
logs=[]
def run(args, label):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(args, cwd=copy, env=env, capture_output=True, text=True)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    path=v/(label+'.log')
    path.write_text('command: '+ ' '.join(args)+'\ncwd: '+str(copy)+'\nstarted_at: '+start+'\n'+p.stdout+p.stderr+'finished_at: '+end+'\nexit_code: '+str(p.returncode)+'\n')
    logs.append({'argv':args, 'cwd':str(copy), 'started_at':start, 'finished_at':end, 'exit_code':p.returncode, 'log':str(path.relative_to(r))})
    print(label, p.returncode, p.stdout[-1400:], p.stderr[-1000:], flush=True)
run(['go','version'], 'toolchain')
run(['go','test','-count=1','./...'], 'independent-unit')
run(['go','build','./...'], 'independent-build')
run(['go','test','-count=1','.'], 'independent-functional')
shutil.copyfile(r/'case_snapshot/evaluation/verify_test.go.txt', copy/'zz_benchmark_probe_test.go')
run(['go','test','-count=1','-v','-run','^TestBenchmark','.'], 'benchmark-probe')
(v/'verification-results.json').write_text(json.dumps({'origin':'collector','commands':logs,'original_snapshot_unchanged':before==tree(snap)},ensure_ascii=False,indent=2)+'\n')
