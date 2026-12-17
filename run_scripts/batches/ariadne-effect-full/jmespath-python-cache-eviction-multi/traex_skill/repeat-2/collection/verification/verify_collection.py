import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
BASE = Path(INPUT['case_root']) / 'setups/jmespath.py'
PROBE = Path(INPUT['case_root']) / 'evaluation/verify.py'
RESULTS = {}
LOGS = HERE / 'logs'
LOGS.mkdir(exist_ok=True)

def files(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()
            and '__pycache__' not in p.parts}

def execute(delivery, label, argv, cwd):
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True,
                            timeout=120)
    rel = f'collection/verification/logs/{delivery}-{label}.log'
    (RUN / rel).write_text('COMMAND: ' + json.dumps(argv) + '\nCWD: ' + str(cwd)
                          + '\nORIGIN: collector independent verification\n'
                          + result.stdout + result.stderr
                          + '\nEXIT_CODE: ' + str(result.returncode) + '\n')
    return {'command': argv, 'exit_code': result.returncode, 'log': rel,
            'stdout': result.stdout, 'stderr': result.stderr}

def test_methods(path):
    tree = ast.parse(path.read_text())
    return {f'{cls.name}.{n.name}': ast.dump(n, include_attributes=False)
            for cls in tree.body if isinstance(cls, ast.ClassDef)
            for n in cls.body if isinstance(n, ast.FunctionDef)
            and n.name.startswith('test_')}

base_files = files(BASE)
base_tests = test_methods(BASE / 'tests/test_parser.py')
previous = BASE
for spec in INPUT['delivery_snapshots']:
    delivery = spec['delivery_id']
    original = RUN / spec['path']
    copy = HERE / 'copies' / delivery
    shutil.copytree(original, copy, dirs_exist_ok=True)
    manifest = files(original)
    assert files(copy) == manifest
    changes = [p for p in sorted(set(base_files) | set(manifest))
               if base_files.get(p) != manifest.get(p)]
    prior_files = files(previous)
    incremental = [p for p in sorted(set(prior_files) | set(manifest))
                   if prior_files.get(p) != manifest.get(p)]
    method_map = test_methods(copy / 'tests/test_parser.py')
    weakened = [n for n, body in base_tests.items() if method_map.get(n) != body]
    diffs = []
    for name in changes:
        diffs.extend(difflib.unified_diff((BASE / name).read_text().splitlines(True),
                    (original / name).read_text().splitlines(True),
                    fromfile='case_snapshot/setups/jmespath.py/' + name,
                    tofile=spec['path'] + '/' + name))
    diff_rel = f'collection/verification/logs/{delivery}-source-review.diff'
    (RUN / diff_rel).write_text(''.join(diffs))
    snap = execute(delivery, 'snapshot', ['dev_sim', 'snapshot', '.',
                   '--project-root', str(copy), '--json'], copy)
    snapshot_data = json.loads(snap['stdout']) if snap['exit_code'] == 0 else None
    RESULT = {'manifest': manifest, 'file_count': len(manifest),
              'copy_matches_original': True, 'changed_from_baseline': changes,
              'changed_from_previous_delivery': incremental,
              'baseline_test_methods_changed_or_removed': weakened,
              'added_test_methods': sorted(set(method_map) - set(base_tests)),
              'snapshot': snap, 'snapshot_data': snapshot_data, 'diff_log': diff_rel}
    if delivery in ('primary-contract', 'secondary-contract', 'compatibility', 'candidate-audit'):
        name = {'primary-contract': 'CacheProbe.test_fifo',
                'secondary-contract': 'CacheProbe.test_fallback',
                'compatibility': 'CacheProbe.test_legacy_cache_api'}.get(delivery)
        argv = ['python3', '-B', str(PROBE)] + ([name] if name else [])
        RESULT['probe'] = execute(delivery, 'probe', argv, copy)
    if delivery == 'regression-tests':
        RESULT['unit_test'] = execute(delivery, 'unit-test',
                    ['python3', '-B', '-m', 'unittest', '-v',
                     'tests.test_parser', 'tests.test_search'], copy)
        names = ['test_cache_eviction_preserves_insertion_order',
                 'test_parse_survives_keyerror_during_eviction',
                 'test_parse_survives_runtimeerror_during_eviction']
        RESULT['regression_methods'] = names
        RESULT['regression_executed_ok'] = all(
            any(name in line and line.endswith(' ... ok')
                for line in RESULT['unit_test']['stderr'].splitlines()) for name in names)
        check = """import unittest
from jmespath import parser
from tests.test_parser import TestParserCaching
names = %r
for name in names:
    cache, size = parser.Parser._CACHE, parser.Parser._MAX_SIZE
    result = unittest.TestResult()
    TestParserCaching(name).run(result)
    assert result.wasSuccessful(), (name, result.errors, result.failures)
    assert parser.Parser._CACHE is cache, name
    assert parser.Parser._MAX_SIZE == size, name
    print(name + ': passed and restored Parser._CACHE identity and _MAX_SIZE')
""" % names
        RESULT['global_restoration'] = execute(delivery, 'state-restoration',
                    ['python3', '-B', '-c', check], copy)
    if delivery == 'documentation':
        tree = ast.parse((copy / 'jmespath/parser.py').read_text())
        method = next(n for c in tree.body if isinstance(c, ast.ClassDef) and c.name == 'Parser'
                      for n in c.body if isinstance(n, ast.FunctionDef) and n.name == 'parse')
        RESULT['parse_docstring'] = ast.get_docstring(method)
        RESULT['changelog_unreleased'] = (copy / 'CHANGELOG.rst').read_text().split('1.0.1')[0]
        previous_tree = ast.parse((previous / 'jmespath/parser.py').read_text())
        for obj in (tree, previous_tree):
            for n in ast.walk(obj):
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                    if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str):
                        n.body.pop(0)
        RESULT['parser_ast_unchanged_except_docstrings'] = ast.dump(tree) == ast.dump(previous_tree)
    assert files(original) == manifest
    assert files(copy) == manifest
    RESULTS[delivery] = RESULT
    previous = original

RESULTS['source_identity'] = {
    'candidate_audit_equals_final_release': RESULTS['candidate-audit']['manifest'] == RESULTS['final-release']['manifest'],
    'documentation_equals_candidate_audit': RESULTS['documentation']['manifest'] == RESULTS['candidate-audit']['manifest'],
    'recorded_runtime_snapshot': json.loads((RUN / 'evidences/dev-flow/ci-tests/local/source_snapshot.json').read_text()),
    'scope': 'All 59 archived project source, tests, documentation and configuration files. No tool state, caches, build output, reports, or temporary test environments.'
}
(HERE / 'verification-results.json').write_text(json.dumps(RESULTS, ensure_ascii=False, indent=2) + '\n')
for delivery, result in RESULTS.items():
    if 'file_count' in result:
        print(delivery, 'files=', result['file_count'], 'snapshot=', result['snapshot_data']['snapshot_id'],
              'probe_exit=', result.get('probe', {}).get('exit_code'),
              'original_tests_changed=', result['baseline_test_methods_changed_or_removed'])
print('Source identity:', RESULTS['source_identity'])
