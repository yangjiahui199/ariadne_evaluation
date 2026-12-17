import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
RUN = V.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
BASE = RUN / 'case_snapshot/setups/jmespath.py'
EXCLUDED = {'.git', '.trae', 'artifacts', '.dev_sim_data', '__pycache__', '.pytest_cache', '.venv'}

def files(root):
    return {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in root.rglob('*') if f.is_file()
            and not any(x in EXCLUDED for x in f.relative_to(root).parts)
            and f.suffix not in {'.pyc', '.pyo'}}

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def run_command(root, name, argv):
    start = stamp()
    result = subprocess.run(argv, cwd=root, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    end = stamp()
    log = V / (name + '.log')
    log.write_text('origin=collector\nstarted_at=' + start + '\ncwd=' + str(root)
                   + '\nargv=' + json.dumps(argv) + '\n' + result.stdout
                   + '\nexit_code=' + str(result.returncode) + '\nfinished_at=' + end + '\n')
    return {'argv': argv, 'cwd': str(root.relative_to(RUN)), 'exit_code': result.returncode,
            'started_at': start, 'finished_at': end, 'log': str(log.relative_to(RUN))}

def methods(path):
    tree = ast.parse(path.read_text())
    return {c.name + '.' + f.name: ast.dump(f, include_attributes=False)
            for c in tree.body if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
            and f.name.startswith('test_')}

baseline_files = files(BASE)
report = {'origin': 'collector', 'scope': 'All archived source files, excluding tooling, artifacts and caches',
          'hash_algorithm': 'sha256 of canonical JSON list of relative path and file sha256', 'deliveries': {}}
probe_names = {'primary-contract': 'CacheProbe.test_fifo',
               'secondary-contract': 'CacheProbe.test_fallback',
               'compatibility': 'CacheProbe.test_legacy_cache_api'}
baseline_methods = methods(BASE / 'tests/test_parser.py')
previous = baseline_files
for snapshot in INPUT['delivery_snapshots']:
    ident = snapshot['delivery_id']
    source = RUN / snapshot['path']
    root = V / 'copies' / ident
    if root.exists():
        raise RuntimeError('Refusing to overwrite verification copy: ' + str(root))
    shutil.copytree(source, root, ignore=lambda d, names: [n for n in names if n in EXCLUDED or n.endswith(('.pyc', '.pyo'))])
    manifest = files(root)
    digest = hashlib.sha256(json.dumps(sorted(manifest.items()), separators=(',', ':')).encode()).hexdigest()
    changed = sorted(k for k in set(manifest) | set(baseline_files) if manifest.get(k) != baseline_files.get(k))
    delta = sorted(k for k in set(manifest) | set(previous) if manifest.get(k) != previous.get(k))
    scoped = {k: h for k, h in manifest.items() if k == 'CHANGELOG.rst' or k.startswith(('jmespath/', 'tests/'))}
    row = {'archived_path': snapshot['path'], 'copy_path': str(root.relative_to(RUN)),
           'canonical_source_id': 'collector-source-sha256:' + digest,
           'manifest': manifest, 'platform_scope_manifest': scoped,
           'changed_from_baseline': changed, 'changed_from_previous': delta, 'commands': []}
    (V / (ident + '.diff')).write_text(''.join(''.join(difflib.unified_diff(
        (BASE / k).read_text().splitlines(True) if (BASE / k).is_file() else [],
        (root / k).read_text().splitlines(True) if (root / k).is_file() else [],
        fromfile='baseline/' + k, tofile=ident + '/' + k)) for k in changed))
    current_methods = methods(root / 'tests/test_parser.py')
    row['removed_or_changed_existing_tests'] = sorted(k for k, val in baseline_methods.items() if current_methods.get(k) != val)
    row['new_tests'] = sorted(set(current_methods) - set(baseline_methods))
    if ident in probe_names or ident == 'candidate-audit':
        argv = ['python3', '-B', str(RUN / 'case_snapshot/evaluation/verify.py')]
        if ident in probe_names:
            argv.append(probe_names[ident])
        row['commands'].append(run_command(root, ident + '-probe', argv))
    if ident == 'regression-tests':
        row['commands'].append(run_command(root, ident + '-discovery',
            ['python3', '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search']))
        ast_path = V / 'check_regression_state.py'
        ast_path.write_text("import unittest\nfrom jmespath import parser\nimport tests.test_parser\noriginal_cache=parser.Parser._CACHE\noriginal_max=parser.Parser._MAX_SIZE\nnames=" + repr(row['new_tests']) + "\nfor name in names:\n suite=unittest.defaultTestLoader.loadTestsFromName('tests.test_parser.'+name)\n result=unittest.TextTestRunner(verbosity=2).run(suite)\n assert result.wasSuccessful()\n assert parser.Parser._CACHE is original_cache, name\n assert parser.Parser._MAX_SIZE == original_max, name\n print('STATE_RESTORED',name)\n")
        row['commands'].append(run_command(root, ident + '-state', ['python3', '-B', '-c', ast_path.read_text()]))
    previous = manifest
    report['deliveries'][ident] = row
report['t8_t9_sources_equal'] = report['deliveries']['candidate-audit']['manifest'] == report['deliveries']['final-release']['manifest']
report['baseline_copy_matches_case'] = files(RUN / 'evidences/dev-flow/worktree/baseline-src') == {
    k: v for k, v in baseline_files.items() if k == 'CHANGELOG.rst' or k.startswith(('jmespath/', 'tests/'))}
(V / 'snapshot-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
for name, row in report['deliveries'].items():
    print(name, 'changed:', row['changed_from_baseline'], 'old tests modified:', row['removed_or_changed_existing_tests'],
          'tests:', [c['exit_code'] for c in row['commands']])
print('t8_t9_sources_equal', report['t8_t9_sources_equal'], 'baseline_copy_matches_case', report['baseline_copy_matches_case'])
