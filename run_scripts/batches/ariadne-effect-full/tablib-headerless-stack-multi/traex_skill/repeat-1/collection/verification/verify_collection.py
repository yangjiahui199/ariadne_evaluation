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
def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
def command(label, argv, cwd, env=None):
    start = now()
    r = subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True)
    log = {'argv': argv, 'cwd': str(cwd), 'started_at': start, 'finished_at': now(),
           'exit_code': r.returncode, 'stdout': r.stdout, 'stderr': r.stderr,
           'environment': {k: env[k] for k in ['PYTHONPATH', 'PYTHONDONTWRITEBYTECODE'] if env and k in env}}
    (V / (label + '.json')).write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
    print(label, r.returncode, (r.stdout + r.stderr)[-450:])
    return log
def manifest(root):
    return [{'path': str(p.relative_to(root)), 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(root.rglob('*')) if p.is_file() and not any(x in p.parts for x in ['__pycache__', '.pytest_cache', '.git', '.trae', 'artifacts'])]

snapshots = {}
baseline = B / 'case_snapshot/setups/tablib'
bm = {x['path']:x['sha256'] for x in manifest(baseline)}
base_ast = ast.parse((baseline / 'src/tablib/core.py').read_text())
for s in I['delivery_snapshots']:
    name = s['delivery_id']
    original = B / s['path']
    copy = V / ('copy-' + name)
    if not copy.exists():
        shutil.copytree(original, copy)
    full = manifest(original)
    source = [x for x in full if x['path'].startswith(('src/', 'tests/'))]
    digest = hashlib.sha256(json.dumps(source, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    mapping = {x['path']:x['sha256'] for x in full}
    changed = sorted(k for k in bm.keys() | mapping.keys() if bm.get(k) != mapping.get(k))
    tree = ast.parse((original / 'src/tablib/core.py').read_text())
    def omit_stack(t):
        t = ast.parse(ast.unparse(t))
        for node in ast.walk(t):
            if isinstance(node, ast.ClassDef) and node.name == 'Dataset':
                node.body = [x for x in node.body if not isinstance(x, ast.FunctionDef) or x.name != 'stack_cols']
        return ast.dump(t, include_attributes=False)
    tests_text = (original / 'tests/test_tablib.py').read_text()
    funcs = [x for x in ast.walk(ast.parse(tests_text)) if isinstance(x, ast.FunctionDef) and x.name.startswith('test_') and 'stack' in x.name]
    original_tests = {x.name:ast.dump(x,include_attributes=False) for x in ast.walk(ast.parse((baseline/'tests/test_tablib.py').read_text())) if isinstance(x,ast.FunctionDef) and x.name.startswith('test_')}
    candidate_tests = {x.name:ast.dump(x,include_attributes=False) for x in ast.walk(ast.parse(tests_text)) if isinstance(x,ast.FunctionDef) and x.name.startswith('test_')}
    unchanged_old_tests = all(candidate_tests.get(k)==v for k,v in original_tests.items())
    review = {'delivery_id':name, 'source_snapshot':'collector-src-tests-sha256:' + digest,
              'scope':'All files under src and tests, including stack_cols docstring; excluding caches, reports and tool metadata.',
              'manifest':source, 'full_archived_manifest':full, 'changed_paths_vs_case_baseline':changed,
              'core_outside_stack_cols_unchanged':omit_stack(tree)==omit_stack(base_ast),
              'all_existing_test_functions_unchanged':unchanged_old_tests,
              'stack_tests':[{'name':x.name,'line':x.lineno} for x in funcs],
              'added_tests':sorted(set(candidate_tests)-set(original_tests)),
              'docstring': next(ast.get_docstring(x) for x in ast.walk(tree) if isinstance(x,ast.FunctionDef) and x.name=='stack_cols')}
    snapshots[name] = review
    (V / (name + '-inspection.json')).write_text(json.dumps(review,ensure_ascii=False,indent=2)+'\n')
    diff=''.join(difflib.unified_diff((baseline/'tests/test_tablib.py').read_text().splitlines(True), tests_text.splitlines(True),fromfile='case-baseline/tests/test_tablib.py',tofile=name+'/tests/test_tablib.py'))
    (V/(name+'-tests.diff')).write_text(diff)
    print(name,review['source_snapshot'],changed,review['all_existing_test_functions_unchanged'])

probe = str(B / 'case_snapshot/evaluation/verify.py')
for name,test in [('primary-contract','StackProbe.test_headerless'),('secondary-contract','StackProbe.test_order_immutable'),('compatibility','StackProbe.test_validation'),('candidate-audit',None)]:
    command(name+'-probe', ['python3','-B',probe]+([test] if test else []), V/('copy-'+name))

deps = V / 'test-deps'
command('collector-dependencies', ['python3','-m','pip','install','--target',str(deps),'pytest>=8,<10','xlrd','odfpy','openpyxl'], V)
env = os.environ.copy()
env.update(PYTHONPATH='src:'+str(deps),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
args=['python3','-m','pytest','-o','addopts=','-q','tests/test_tablib.py','-k','stack']
command('regression-tests-pytest', args, V/'copy-regression-tests',env)
command('regression-tests-discovery', args+['--collect-only'], V/'copy-regression-tests',env)
(V/'source-comparison.json').write_text(json.dumps({'scope':'src + tests (stack_cols documentation included); full archive manifests also compared',
    'candidate_audit_final_release_same_source': snapshots['candidate-audit']['manifest']==snapshots['final-release']['manifest'],
    'candidate_audit_final_release_same_full_archive':snapshots['candidate-audit']['full_archived_manifest']==snapshots['final-release']['full_archived_manifest'],
    'snapshots':{k:v['source_snapshot'] for k,v in snapshots.items()}},ensure_ascii=False,indent=2)+'\n')
