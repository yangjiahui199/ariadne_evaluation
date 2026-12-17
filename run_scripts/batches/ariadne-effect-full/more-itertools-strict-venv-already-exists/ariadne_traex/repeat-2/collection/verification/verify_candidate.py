import ast
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
SNAP = RUN / 'evidences/delivery-snapshots/more-itertools-strict-venv-already-exists'
COPY = HERE / 'candidate-copy'
calls = json.loads((HERE / 'tool-index.json').read_text())
review_id = '49b6d56284598f3b5a58c763203f10f12f36f85c109a5b49a118365b7fb506e0'
manifest_call = next(c for c in calls if c['name'] == 'Bash' and 'dev_sim snapshot' in str(c['args'])
                     and 'manifest' in str(c['args']) and '"snapshot_id":"' + review_id + '"' in str(c.get('output')))
manifest = next(json.loads(line) for line in manifest_call['output'].splitlines()
                if line.startswith('{') and json.loads(line).get('snapshot_id') == review_id)
checks = []
for entry in manifest['manifest']:
    path = SNAP / entry['path']
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    checks.append(dict(path=entry['path'], expected_sha256=entry['sha256'], actual_sha256=actual,
                       matches=actual == entry['sha256']))
binding = {'review_snapshot': review_id, 'source_snapshot': 'afea95eadd2b095349f26883f39207753d35c82c100c792c4c0b2d31e77d47fb',
           'manifest_evidence': {'path': manifest_call['path'], 'line': manifest_call['output_line']},
           'matches': all(c['matches'] for c in checks), 'entries': checks}
(HERE / 'snapshot-binding.json').write_text(json.dumps(binding, indent=2))
assert binding['matches'], 'Archived candidate differs from runtime review manifest'
shutil.copytree(SNAP, COPY, dirs_exist_ok=True)
shutil.copyfile(RUN / 'case_snapshot/evaluation/verify.py', HERE / 'case_verify.py')
command = ['python3', '-B', str(HERE / 'case_verify.py')]
proc = subprocess.run(command, cwd=COPY, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
(HERE / 'requirements-probe.log').write_text('cwd: collection/verification/candidate-copy\ncommand: ' + ' '.join(command) + '\n' + proc.stdout + '\nexit_code: ' + str(proc.returncode) + '\n')
baseline = RUN / 'case_snapshot/setups/more-itertools'
files = ['more_itertools/more.py', 'more_itertools/more.pyi', 'tests/test_more.py']
diff = ''.join(''.join(difflib.unified_diff((baseline/f).read_text().splitlines(True), (COPY/f).read_text().splitlines(True), fromfile='baseline/'+f, tofile='candidate/'+f)) for f in files)
(HERE / 'candidate-changes.diff').write_text(diff)
def methods(root):
    tree = ast.parse((root/'tests/test_more.py').read_text())
    return {(c.name, f.name): ast.dump(f, include_attributes=False)
            for c in tree.body if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
old, new = methods(baseline), methods(COPY)
modified = [list(k) for k in old if new.get(k) != old[k]]
added = [list(k) for k in new if k not in old]
script_unchanged = (RUN/'case_snapshot/setups/scripts/create_env.py').read_bytes() == (COPY/'scripts/create_env.py').read_bytes()
protected = ['pyproject.toml','setup.cfg','setup.py','tox.ini','Makefile','MANIFEST.in']
protected += [str(p.relative_to(baseline)) for p in (baseline/'requirements').rglob('*') if p.is_file()]
inspection = {'original_test_methods': len(old), 'modified_or_missing_original_test_methods': modified,
              'added_test_methods': added, 'create_env_script_unchanged': script_unchanged,
              'protected_files_unchanged': {f: (baseline/f).read_bytes() == (COPY/f).read_bytes() for f in protected},
              'docs_types_probe_passed': 'test_docs_and_type_declaration' in proc.stdout and proc.returncode == 0}
(HERE / 'regression-inspection.json').write_text(json.dumps(inspection, indent=2))
print(json.dumps({'snapshot_bound':binding['matches'], 'probe_exit_code':proc.returncode, 'inspection':inspection}, indent=2))
print(proc.stdout)
