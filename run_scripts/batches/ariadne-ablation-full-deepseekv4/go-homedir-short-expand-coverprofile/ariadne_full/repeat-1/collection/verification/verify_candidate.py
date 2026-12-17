import hashlib
import json
import pathlib
import shutil
import subprocess
import os

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
snapshot = B / 'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile'
copy = V / 'candidate-copy'
copy.mkdir(exist_ok=True)
for f in snapshot.iterdir():
    if f.is_file():
        shutil.copy2(f, copy / f.name)
shutil.copytree(B / 'case_snapshot/setups/ci-fixtures', copy / 'ci-fixtures', dirs_exist_ok=True)
report = {'snapshot_path': str(snapshot.relative_to(B)), 'files': {}, 'commands': [], 'scope': {}}
source = json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())
manifest = source['raw_responses']['review']['response']['manifest']
for entry in manifest:
    f = snapshot / entry['path']
    actual = hashlib.sha256(f.read_bytes()).hexdigest()
    report['files'][entry['path']] = {'sha256': actual, 'runtime_sha256': entry['sha256'], 'matches': actual == entry['sha256']}
baseline = B / 'case_snapshot/setups/go-homedir'
old = (baseline / 'homedir.go').read_text()
new = (copy / 'homedir.go').read_text()
def without_expand(s):
    a = s.index('func Expand(')
    b = s.index('\nfunc ', a + 1)
    return s[:a] + s[b:]
report['scope']['production_outside_expand_unchanged'] = without_expand(old) == without_expand(new)
old_tests = (baseline / 'homedir_test.go').read_text().splitlines()
new_tests = (copy / 'homedir_test.go').read_text().splitlines()
it = iter(new_tests)
report['scope']['old_test_lines_preserved_in_order'] = all(any(x == line for x in it) for line in old_tests)
report['scope']['changed_files'] = [f.name for f in baseline.iterdir() if f.is_file() and f.read_bytes() != (snapshot / f.name).read_bytes()]
report['scope']['no_module_file'] = not (copy / 'go.mod').exists()
report['scope']['fixture_copy_matches_setup'] = (copy / 'ci-fixtures/coverage.out/retained.txt').read_bytes() == (B / 'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes()
env = os.environ.copy()
env['GO111MODULE'] = 'off'
env['GOCACHE'] = str(V / 'go-cache')
commands = [('full-coverage', ['go', 'test', '-count=1', '-coverprofile=' + str(V / 'independent-coverage.out'), '.']), ('local-build', ['go', 'build', '.']), ('expand-regression', ['go', 'test', '-count=1', '-run', 'TestExpand', '.'])]
for name, argv in commands:
    r = subprocess.run(argv, cwd=copy, env=env, capture_output=True, text=True)
    p = V / (name + '.log')
    p.write_text('COMMAND: GO111MODULE=off ' + ' '.join(argv) + '\nCWD: ' + str(copy) + '\nEXIT_CODE: ' + str(r.returncode) + '\nSTDOUT:\n' + r.stdout + '\nSTDERR:\n' + r.stderr)
    report['commands'].append({'name': name, 'argv': argv, 'exit_code': r.returncode, 'log': str(p.relative_to(B))})
shutil.copy2(B / 'case_snapshot/evaluation/verify_test.go.txt', copy / 'zz_benchmark_probe_test.go')
argv = ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.']
r = subprocess.run(argv, cwd=copy, env=env, capture_output=True, text=True)
p = V / 'benchmark-probes.log'
p.write_text('COMMAND: GO111MODULE=off ' + ' '.join(argv) + '\nCWD: ' + str(copy) + '\nEXIT_CODE: ' + str(r.returncode) + '\nSTDOUT:\n' + r.stdout + '\nSTDERR:\n' + r.stderr)
report['commands'].append({'name': 'benchmark-probes', 'argv': argv, 'exit_code': r.returncode, 'log': str(p.relative_to(B))})
report['scope']['fixture_directory_retained_after_tests'] = (copy / 'ci-fixtures/coverage.out').is_dir()
report['scope']['fixture_content_retained_after_tests'] = (copy / 'ci-fixtures/coverage.out/retained.txt').read_bytes() == (B / 'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes()
(V / 'independent-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
