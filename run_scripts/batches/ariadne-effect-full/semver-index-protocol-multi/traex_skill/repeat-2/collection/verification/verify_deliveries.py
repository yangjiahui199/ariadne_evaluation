import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
EXCLUDES = {'.git', '.trae', '.dev_sim_data', 'artifacts', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache', 'build', 'dist'}

def manifest(root):
    entries = []
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if any(part in EXCLUDES or part.endswith('.egg-info') for part in rel.parts) or p.suffix in {'.pyc', '.pyo'}:
            continue
        if p.is_symlink():
            entries.append({'path': rel.as_posix(), 'kind': 'symlink', 'target': os.readlink(p)})
        elif p.is_file():
            entries.append({'path': rel.as_posix(), 'kind': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    raw = json.dumps(entries, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    return 'collector-source-sha256:' + hashlib.sha256(raw).hexdigest(), entries

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

def execute(name, argv, cwd):
    start = now()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONPATH='src')
    proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True)
    log = {'command': argv, 'cwd': str(cwd), 'started_at': start, 'finished_at': now(), 'exit_code': proc.returncode, 'stdout': proc.stdout, 'stderr': proc.stderr, 'origin': 'collector'}
    (HERE / (name + '.json')).write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
    print(name, proc.returncode, (proc.stdout + proc.stderr)[-300:].strip())
    return log

results = {}
baseline = RUN / 'case_snapshot/setups/python-semver'
base_id, base_entries = manifest(baseline)
base_map = {x['path']: x for x in base_entries}
for record in INPUT['delivery_snapshots']:
    did = record['delivery_id']
    src = RUN / record['path']
    dst = HERE / 'copies' / did
    shutil.copytree(src, dst, symlinks=True, ignore=shutil.ignore_patterns(*EXCLUDES, '*.pyc', '*.pyo', '*.egg-info'))
    sid, entries = manifest(src)
    copy_id, _ = manifest(dst)
    assert sid == copy_id
    emap = {x['path']: x for x in entries}
    changed = [k for k in sorted(set(emap) | set(base_map)) if emap.get(k) != base_map.get(k)]
    scope_ok = all(k in {'src/semver/version.py', 'tests/test_index.py', 'docs/usage/access-parts-through-index.rst'} or k.startswith('changelog.d/') for k in changed)
    row = {'source_snapshot': sid, 'source_path': record['path'], 'copy_path': str(dst.relative_to(RUN)), 'manifest': entries, 'copy_matches': True, 'changed_files_from_baseline': changed, 'scope_ok': scope_ok}
    if did in {'primary-contract', 'secondary-contract', 'compatibility', 'candidate-audit'}:
        named = {'primary-contract': 'IndexProbe.test_direct_index', 'secondary-contract': 'IndexProbe.test_slice_index', 'compatibility': 'IndexProbe.test_invalid_index'}
        argv = ['python3', '-B', str(RUN / 'case_snapshot/evaluation/verify.py')]
        if did in named:
            argv.append(named[did])
        row['probe'] = execute(did + '-probe', argv, dst)
    if did == 'regression-tests':
        row['regression'] = execute(did + '-pytest', ['python3', '-B', '-m', 'pytest', '-o', 'addopts=', '-q', '-vv', 'tests/test_index.py', 'tests/test_compare.py'], dst)
        old_test = (baseline / 'tests/test_index.py').read_text()
        new_test = (src / 'tests/test_index.py').read_text()
        row['baseline_test_preserved_verbatim'] = new_test.startswith(old_test)
        row['no_added_skip_or_xfail'] = 'skip' not in new_test[len(old_test):] and 'xfail' not in new_test[len(old_test):]
    if did == 'documentation':
        row['docstring'] = execute(did + '-docstring', ['python3', '-B', '-c', 'import doctest,semver; from semver import Version; obj=Version.__getitem__; t=doctest.DocTestParser().get_doctest(obj.__doc__, {"semver":semver}, "Version.__getitem__", "src/semver/version.py", 614); r=doctest.DocTestRunner(verbose=True); r.run(t); result=r.summarize(); raise SystemExit(bool(result.failed))'], dst)
        row['documentation_excerpt'] = (src / 'docs/usage/access-parts-through-index.rst').read_text()
    # This command hashes files in the isolated copy; it does not create a platform task.
    row['platform_source_hash'] = execute(did + '-src-tests-hash', ['/usr/bin/dev_sim', 'snapshot', 'src', 'tests', '--project-root', str(dst), '--json'], dst)
    assert manifest(src)[0] == sid
    results[did] = row

results['comparison'] = {'baseline_source_snapshot': base_id, 'baseline_manifest': base_entries, 't8_t9_same_source': results['candidate-audit']['source_snapshot'] == results['final-release']['source_snapshot'], 'source_scope': 'All repository files and symlink targets, including src, tests, docs and changelog; excluding VCS, agent configuration, task data, artifacts, caches, build products and test dependencies.'}
(HERE / 'source-verification.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
