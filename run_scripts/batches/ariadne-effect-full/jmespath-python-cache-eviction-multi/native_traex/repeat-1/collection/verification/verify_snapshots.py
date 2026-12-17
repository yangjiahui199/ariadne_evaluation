import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
session_path = B / I['sessions'][0]['path']
events = [json.loads(s) for s in session_path.read_text().splitlines()]

def embedded_json(output):
    result = []
    for line in output.splitlines():
        try:
            x = json.loads(line)
            if isinstance(x, dict): result.append(x)
        except json.JSONDecodeError:
            pass
    return result

runtime_manifests = {}
for n, e in enumerate(events, 1):
    p = e['payload']
    if e['type'] == 'response_item' and p.get('type') == 'function_call_output':
        for x in embedded_json(p.get('output', '')):
            if 'manifest' in x and 'snapshot_id' in x:
                runtime_manifests[x['snapshot_id']] = {'manifest': x['manifest'], 'line': n}

def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*')
            if p.is_file() and not any(k in p.relative_to(root).parts for k in
            ('.git', '.trae', '.dev_sim_data', '__pycache__', '.pytest_cache', 'build', 'dist'))}

def manifest(files):
    return [{'path': k, 'type': 'file', 'sha256': hashlib.sha256(v).hexdigest()}
            for k, v in sorted(files.items())]

def identity(files):
    m = manifest(files)
    for sid, entry in runtime_manifests.items():
        if m == entry['manifest']: return sid
    return 'collector-source-sha256:' + hashlib.sha256(json.dumps(m, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()

def execute(did, label, argv):
    cwd = V / 'copies' / did
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTHONPATH', None)
    begin = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    r = subprocess.run(argv, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    log = V / 'logs' / (did + '-' + label + '.log')
    log.parent.mkdir(exist_ok=True)
    log.write_text('collector independent verification\n' + json.dumps({'argv': argv, 'cwd': str(cwd), 'started_at': begin, 'finished_at': end}, ensure_ascii=False) + '\n' + r.stdout + '\nEXIT_CODE=' + str(r.returncode) + '\n')
    return {'log': str(log.relative_to(B)), 'exit_code': r.returncode, 'argv': argv}

baseline = tree(B / 'case_snapshot/setups/jmespath.py')
report = {'scope': 'all source files; excludes runtime environments, caches, build artifacts and reports',
          'identity_algorithm': 'reuse observed dev_sim snapshot_id only when the entire per-file manifest equals the archive; otherwise collector-source-sha256 is SHA256 of compact sorted manifest JSON, computed during collection, not a runtime declaration',
          'runtime_manifest_evidence': runtime_manifests,
          'baseline': {'source_snapshot': identity(baseline), 'manifest': manifest(baseline)}, 'deliveries': {}}
for snap in I['delivery_snapshots']:
    did = snap['delivery_id']; src = B / snap['path']; dst = V / 'copies' / did
    if dst.exists(): raise RuntimeError('Refuse to replace existing verification copy: ' + str(dst))
    dst.parent.mkdir(exist_ok=True)
    shutil.copytree(src, dst)
    files = tree(src)
    changed = [k for k in sorted(set(files) | set(baseline)) if files.get(k) != baseline.get(k)]
    diff = ''.join(''.join(difflib.unified_diff(baseline.get(k, b'').decode().splitlines(True), files.get(k, b'').decode().splitlines(True), fromfile='baseline/'+k, tofile=did+'/'+k)) for k in changed)
    dp = V / 'logs' / (did + '-source-review.diff'); dp.parent.mkdir(exist_ok=True); dp.write_text(diff)
    entry = {'source_snapshot': identity(files), 'manifest': manifest(files), 'changed_paths': changed,
             'within_allowed_paths': set(changed) <= {'jmespath/parser.py', 'tests/test_parser.py', 'CHANGELOG.rst'},
             'review_diff': str(dp.relative_to(B)), 'probes': []}
    probe = str(B / 'case_snapshot/evaluation/verify.py')
    names = {'primary-contract': 'CacheProbe.test_fifo', 'secondary-contract': 'CacheProbe.test_fallback', 'compatibility': 'CacheProbe.test_legacy_cache_api'}
    if did in names:
        entry['probes'].append(execute(did, 'probe', [sys.executable, '-B', probe, names[did]]))
    if did == 'candidate-audit':
        entry['probes'].append(execute(did, 'all-probes', [sys.executable, '-B', probe]))
    if did == 'regression-tests':
        entry['probes'].append(execute(did, 'regression-discovery', [sys.executable, '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search']))
    # Preserve existing tests by comparing their ASTs; inspect additions separately.
    def methods(data):
        a = ast.parse(data)
        return {c.name+'.'+f.name: ast.dump(f, include_attributes=False)
                for c in a.body if isinstance(c, ast.ClassDef)
                for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f.name.startswith('test_')}
    old, new = methods(baseline['tests/test_parser.py']), methods(files['tests/test_parser.py'])
    entry['existing_tests_changed_or_removed'] = [k for k,v in old.items() if new.get(k) != v]
    entry['new_tests'] = [k for k in new if k not in old]
    report['deliveries'][did] = entry
report['t8_t9_same_source'] = report['deliveries']['candidate-audit']['manifest'] == report['deliveries']['final-release']['manifest']
(V / 'snapshot-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({k:{'source_snapshot':v['source_snapshot'], 'changed_paths':v['changed_paths'], 'probes':v['probes'], 'old_tests_modified':v['existing_tests_changed_or_removed']} for k,v in report['deliveries'].items()},ensure_ascii=False,indent=2))
print('T8/T9 source equality:',report['t8_t9_same_source'])
