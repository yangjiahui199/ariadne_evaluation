import concurrent.futures
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = pathlib.Path(INPUT['run_dir'])
BASELINE = json.loads((RUN / 'evidences/dev-flow/worktree/baseline.json').read_text())
PROBE = RUN / 'case_snapshot/evaluation/verify_test.go.txt'

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

def verify(snapshot):
    ident = snapshot['delivery_id']
    source = RUN / snapshot['path']
    target = HERE / 'copies' / ident
    target.parent.mkdir(exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True)
    hashes = manifest(source)
    baseline = {e['path']: e['sha256'] for e in BASELINE['manifest']}
    result = {'delivery_id': ident, 'source_path': snapshot['path'],
              'manifest': hashes, 'changed_from_baseline': sorted(k for k in hashes if hashes[k] != baseline.get(k)),
              'added': sorted(hashes.keys() - baseline.keys()),
              'removed': sorted(baseline.keys() - hashes.keys()), 'commands': []}
    selector = {'primary-contract': '^TestBenchmarkTaggedPointer$',
                'secondary-contract': '^TestBenchmarkSquashAndTag$',
                'compatibility': '^TestBenchmarkLeafAndReverse$',
                'candidate-audit': '^TestBenchmark'}.get(ident)
    commands = []
    if selector:
        shutil.copyfile(PROBE, target / 'zz_benchmark_probe_test.go')
        commands.append(['go', 'test', '-count=1', '-v', '-run', selector, '.'])
    if ident == 'regression-tests':
        commands.append(['go', 'test', '-count=1', '-json', './...'])
    env = dict(os.environ, GOTOOLCHAIN='local', GOPROXY='off', GOSUMDB='off',
               GOCACHE=str(HERE / 'go-cache'), GOPATH=str(HERE / 'go-path'),
               GOTMPDIR=str(HERE / 'go-tmp'))
    for index, argv in enumerate(commands, 1):
        started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        completed = subprocess.run(argv, cwd=target, env=env, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        log = HERE / f'{ident}-verification-{index}.log'
        log.write_text('COMMAND: ' + ' '.join(argv) + '\nCWD: ' + str(target) + '\n' + completed.stdout + '\nEXIT_CODE: ' + str(completed.returncode) + '\n')
        result['commands'].append({'argv': argv, 'exit_code': completed.returncode,
                                   'started_at': started, 'finished_at': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z'),
                                   'log': str(log.relative_to(RUN))})
    result['original_manifest_unchanged'] = manifest(source) == hashes
    return result

for folder in ['go-cache', 'go-path', 'go-tmp']:
    (HERE / folder).mkdir(exist_ok=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(verify, INPUT['delivery_snapshots']))
audit = next(x for x in results if x['delivery_id'] == 'candidate-audit')
release = next(x for x in results if x['delivery_id'] == 'final-release')
report = {'snapshots': results, 't8_t9_same_review_scope': audit['manifest'] == release['manifest']}
(HERE / 'verification-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'t8_t9_same_review_scope': report['t8_t9_same_review_scope'],
                  'results': [{k: s[k] for k in ['delivery_id', 'changed_from_baseline', 'added', 'removed', 'commands', 'original_manifest_unchanged']} for s in results]}, ensure_ascii=False, indent=2))
