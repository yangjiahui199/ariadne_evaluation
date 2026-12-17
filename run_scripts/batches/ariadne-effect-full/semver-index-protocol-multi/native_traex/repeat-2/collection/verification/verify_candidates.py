import ast
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
SNAPS = RUN / 'evidences/delivery-snapshots'
BASE = RUN / 'case_snapshot/setups/python-semver'

def manifest(root):
    return [{'path': p.relative_to(root).as_posix(), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(root.rglob('*')) if p.is_file()
            and not any(x in p.relative_to(root).parts for x in ('.git', '.trae', '.dev_sim_data', '__pycache__', '.pytest_cache'))
            and p.suffix not in ('.pyc', '.pyo')]

def identity(items):
    data = json.dumps(items, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()
    return 'collector-source-sha256:' + hashlib.sha256(data).hexdigest()

def execute(delivery, argv, label, extra_env=None):
    cwd = HERE / 'copies' / delivery
    env = os.environ.copy()
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(cwd / 'src'), PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
    if extra_env: env.update(extra_env)
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    data = {'delivery_id': delivery, 'source_snapshot': records[delivery]['source_snapshot'],
            'cwd': str(cwd.relative_to(RUN)), 'argv': argv, 'command': shlex.join(argv),
            'environment': {k: env[k] for k in ['PYTHONPATH', 'PYTHONDONTWRITEBYTECODE', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD']},
            'collector_started_at': start, 'collector_finished_at': end,
            'exit_code': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
    (HERE / 'logs' / (label + '.json')).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print(label, 'exit', p.returncode, (p.stdout + p.stderr)[-650:])

(HERE / 'copies').mkdir(exist_ok=True)
(HERE / 'logs').mkdir(exist_ok=True)
records = {}
base_items = manifest(BASE)
base_map = {x['path']: x['sha256'] for x in base_items}
old = ast.parse((BASE / 'tests/test_index.py').read_text())
old_functions = {n.name: ast.dump(n, include_attributes=False) for n in old.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
for snap in INPUT['delivery_snapshots']:
    d = snap['delivery_id']
    source = SNAPS / d
    target = HERE / 'copies' / d
    shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '.pytest_cache', '.git', '.trae', '.dev_sim_data'))
    items = manifest(source)
    assert manifest(target) == items
    mm = {x['path']: x['sha256'] for x in items}
    changed = sorted(k for k in base_map.keys() | mm.keys() if base_map.get(k) != mm.get(k))
    new = ast.parse((source / 'tests/test_index.py').read_text())
    new_functions = {n.name: ast.dump(n, include_attributes=False) for n in new.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    retained = {name: new_functions.get(name) == value for name, value in old_functions.items()}
    records[d] = {'source_snapshot': identity(items), 'runtime_source_snapshot': snap['source_snapshot'],
                  'archive_tree_sha256': snap['archive_tree_sha256'], 'snapshot_at': snap['snapshot_at'],
                  'source_path': snap['path'], 'copy_path': str(target.relative_to(RUN)),
                  'manifest': items, 'changed_from_case_setup': changed,
                  'old_test_functions_unchanged': retained,
                  'new_test_functions': sorted(n for n in new_functions if n not in old_functions and n.startswith('test_'))}
records['_identity_definition'] = 'SHA256 of UTF-8 canonical JSON (sort_keys=True, separators=(comma,colon)) of sorted path/sha256 records; covers all archived source, tests, docs and repository config; excludes .git, .trae, .dev_sim_data, __pycache__, .pytest_cache and .pyc/.pyo. Collector-derived identity, not a runtime snapshot declaration or archive_tree_sha256.'
records['_t8_t9_equal'] = records['candidate-audit']['manifest'] == records['final-release']['manifest']
records['_baseline_manifest'] = base_items
(HERE / 'source-inspection.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
probe = str(RUN / 'case_snapshot/evaluation/verify.py')
for d, name in [('primary-contract', 'IndexProbe.test_direct_index'), ('secondary-contract', 'IndexProbe.test_slice_index'), ('compatibility', 'IndexProbe.test_invalid_index')]:
    execute(d, ['python3', '-B', probe, name], d + '-probe')
execute('regression-tests', ['python3', '-B', '-m', 'pytest', '-o', 'addopts=', '-vv', 'tests/test_index.py', 'tests/test_compare.py'], 'regression-tests-pytest')
doc_script = "import doctest, semver; t=doctest.DocTestParser().get_doctest(semver.Version.__getitem__.__doc__, {'semver':semver}, 'Version.__getitem__', None, 0); r=doctest.DocTestRunner(); r.run(t); s=r.summarize(verbose=True); print('attempted:',s.attempted,'failed:',s.failed); raise SystemExit(bool(s.failed))"
execute('documentation', ['python3', '-B', '-c', doc_script], 'documentation-doctest')
execute('candidate-audit', ['python3', '-B', probe], 'candidate-audit-probes')
print('T8_T9_equal', records['_t8_t9_equal'])
for d in [x['delivery_id'] for x in INPUT['delivery_snapshots']]:
    print(d, records[d]['source_snapshot'], records[d]['changed_from_case_setup'], 'old tests retained', all(records[d]['old_test_functions_unchanged'].values()))
