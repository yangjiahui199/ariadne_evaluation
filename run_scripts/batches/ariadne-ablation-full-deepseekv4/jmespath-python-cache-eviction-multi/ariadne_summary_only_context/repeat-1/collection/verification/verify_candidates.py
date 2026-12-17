import hashlib, json, os, shutil, subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
R = V.parent.parent
entry = json.loads((R / 'collection/collect-input.json').read_text())
def manifest(root):
    result = {}
    for p in sorted(root.rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc', '.pyo'):
            result[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

tests = {'primary-contract': 'CacheProbe.test_fifo', 'secondary-contract': 'CacheProbe.test_fallback', 'compatibility': 'CacheProbe.test_legacy_cache_api', 'candidate-audit': None}
report = {'snapshots': {}, 'checks': {}}
for s in entry['delivery_snapshots']:
    did = s['delivery_id']
    src = R / s['path']
    m = manifest(src)
    identity = hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    report['snapshots'][did] = {'source_snapshot': 'sha256:' + identity, 'files': m, 'snapshot_at': s['snapshot_at'], 'archive_path': s['path'], 'scope': 'all archived source, tests, documentation, and project files; excludes bytecode and __pycache__'}
    if did not in tests and did != 'regression-tests':
        continue
    dst = V / 'copies' / did
    dst.parent.mkdir(exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    if did == 'regression-tests':
        cmd = ['python3', '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search']
    else:
        cmd = ['python3', '-B', str(R / 'case_snapshot/evaluation/verify.py')]
        if tests[did]: cmd.append(tests[did])
    proc = subprocess.run(cmd, cwd=dst, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    log = V / (did + '-acceptance.log')
    log.write_text('cwd: ' + str(dst) + '\nargv: ' + json.dumps(cmd) + '\nexit_code: ' + str(proc.returncode) + '\n' + proc.stdout)
    report['checks'][did] = {'exit_code': proc.returncode, 'command': cmd, 'log': str(log.relative_to(R)), 'output': proc.stdout}
    assert manifest(src) == m
report['release_matches_audit'] = report['snapshots']['candidate-audit']['files'] == report['snapshots']['final-release']['files']
report['t7_removed_regressions'] = report['snapshots']['documentation']['files']['tests/test_parser.py'] != report['snapshots']['regression-tests']['files']['tests/test_parser.py']
(V / 'acceptance-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'checks': {k: v['exit_code'] for k, v in report['checks'].items()}, 'release_matches_audit': report['release_matches_audit'], 't7_removed_regressions': report['t7_removed_regressions']}))
