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

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
SOURCE = RUN / 'evidences/delivery-snapshots/packaging-arbitrary-version-list'
BASE = RUN / 'case_snapshot/setups/packaging'
COPY = HERE / 'candidate-copy'
shutil.copytree(SOURCE, COPY, dirs_exist_ok=True)

def manifest(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

b, c = manifest(BASE), manifest(SOURCE)
changed = sorted(k for k in b.keys() | c.keys() if b.get(k) != c.get(k))
allowed = ['CHANGELOG.rst', 'src/packaging/_parser.py', 'tests/test_requirements.py']
diff = ''.join(''.join(difflib.unified_diff((BASE/k).read_text().splitlines(True),
                    (SOURCE/k).read_text().splitlines(True), fromfile='baseline/'+k,
                    tofile='candidate/'+k)) for k in changed if k in b and k in c)
(HERE / 'candidate.diff').write_text(diff)
session = next((RUN / 'evidences/trae/sessions').rglob('*.jsonl'))
rows = [json.loads(line) for line in session.read_text().splitlines()]
replayed = {}
edit_refs = []
for line, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if p.get('type') == 'function_call' and p.get('name') == 'Edit':
        args = json.loads(p['arguments'])
        relative = Path(args['file_path']).relative_to(RUN / 'workspace').as_posix()
        original = replayed.get(relative, (BASE / relative).read_text())
        assert original.count(args['old_string']) == 1
        replayed[relative] = original.replace(args['old_string'], args['new_string'], 1)
        edit_refs.append({'path': session.relative_to(RUN).as_posix(), 'line': line,
                          'call_id': p['call_id'], 'file': relative})
lineage = {k: v == (SOURCE/k).read_text() for k, v in replayed.items()}
tree = ast.parse((SOURCE / 'tests/test_requirements.py').read_text())
added_tests = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name.startswith('test_arbitrary_version')]
scope = {'changed_files': changed, 'allowed_files': allowed,
         'scope_passed': changed == allowed,
         'runtime_edit_replay_matches_delivery': lineage,
         'runtime_edit_evidence': edit_refs, 'added_regressions': added_tests,
         'baseline_parser_sha256': b['src/packaging/_parser.py'],
         'candidate_source_file_hashes': {k:v for k,v in c.items() if k.startswith('src/')},
         'candidate_tests_file_hashes': {k:v for k,v in c.items() if k.startswith('tests/')},
         'copy_matches_delivery_before_tests': manifest(COPY) == c}
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, indent=2) + '\n')

env = os.environ.copy()
env['PYTHONPATH'] = str(COPY / 'src')
env['PYTHONDONTWRITEBYTECODE'] = '1'
env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
commands = [
    ('probe', [sys.executable, str(RUN / 'case_snapshot/evaluation/verify.py')]),
    ('unit', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py']),
    ('compile', [sys.executable, '-m', 'compileall', '-q', 'src/packaging']),
    ('regression', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py', 'tests/test_markers.py']),
]
results = []
for label, argv in commands:
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(argv, cwd=COPY, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    (HERE / (label + '.log')).write_text(proc.stdout)
    results.append({'name': label, 'command': argv, 'cwd': str(COPY),
                    'environment': {k:env[k] for k in ['PYTHONPATH','PYTHONDONTWRITEBYTECODE','PYTEST_DISABLE_PLUGIN_AUTOLOAD']},
                    'started_at': start, 'finished_at': end, 'exit_code': proc.returncode,
                    'log': 'collection/verification/' + label + '.log',
                    'origin': 'collector'})
(HERE / 'verification-results.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps({'scope_passed': scope['scope_passed'], 'edit_lineage': lineage,
                  'verification': [{k:x[k] for k in ['name','exit_code','log']} for x in results]}, indent=2))
