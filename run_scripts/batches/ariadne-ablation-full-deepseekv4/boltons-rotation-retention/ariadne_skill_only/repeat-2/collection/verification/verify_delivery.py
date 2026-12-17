import ast
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from inspect_evidence import RUN, args, INPUT

ROOT = Path(__file__).resolve().parent
SOURCE = RUN / INPUT['delivery_snapshots'][0]['path']
BASE = RUN / 'case_snapshot/setups/boltons'
COPY = ROOT / 'delivery-copy'
if COPY.exists():
    raise RuntimeError('Verification copy already exists; do not replace it silently')
shutil.copytree(SOURCE, COPY)

def files(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}

original, candidate = files(BASE), files(SOURCE)
changed = sorted(p for p in original if candidate.get(p) != original[p])
added = sorted(set(candidate) - set(original))
missing = sorted(set(original) - set(candidate))
diff = []
for p in changed:
    diff.extend(difflib.unified_diff((BASE/p).read_text().splitlines(True),
                                  (SOURCE/p).read_text().splitlines(True),
                                  fromfile='baseline/'+p, tofile='delivery/'+p))
(ROOT/'delivery.diff').write_text(''.join(diff))

# Reconstruct only the recorded edits as data. Do not execute archived commands.
reconstructed = {p: (BASE/p).read_text() for p in changed}
edits = []
for i in [34, 37, 38, 42]:
    a = args(i)[0]
    p = Path(a['file_path']).relative_to(Path(INPUT['workspace'])).as_posix()
    assert reconstructed[p].count(a['old_string']) == 1
    reconstructed[p] = reconstructed[p].replace(a['old_string'], a['new_string'], 1)
    edits.append({'record_index': i, 'path': p})
matches = {p: reconstructed[p] == (SOURCE/p).read_text() for p in reconstructed}

def without_rotate(text):
    tree = ast.parse(text)
    return ast.dump(ast.Module(body=[n for n in tree.body if not
                    (isinstance(n, ast.FunctionDef) and n.name == 'rotate_file')],
                    type_ignores=[]), include_attributes=False)

prod_scope = without_rotate((BASE/'boltons/fileutils.py').read_text()) == without_rotate((SOURCE/'boltons/fileutils.py').read_text())
old_tests = {n.name: ast.dump(n, include_attributes=False)
             for n in ast.parse((BASE/'tests/test_fileutils.py').read_text()).body
             if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
new_tree = ast.parse((SOURCE/'tests/test_fileutils.py').read_text())
new_tests = {n.name: n for n in new_tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}
changed_tests = sorted(n for n in old_tests if n in new_tests and old_tests[n] != ast.dump(new_tests[n],include_attributes=False))
new_test_names = sorted(set(new_tests) - set(old_tests))
report = {
    'delivery_source': SOURCE.relative_to(RUN).as_posix(),
    'baseline_source': BASE.relative_to(RUN).as_posix(),
    'changed_files': changed, 'added_files': added, 'missing_files': missing,
    'recorded_edits': edits, 'recorded_edit_reconstruction_matches': matches,
    'production_outside_rotate_unchanged': prod_scope,
    'deleted_tests': sorted(set(old_tests)-set(new_tests)),
    'changed_existing_tests': changed_tests, 'added_tests': new_test_names,
    'all_added_tests_use_tmp_path': all('tmp_path' in [a.arg for a in new_tests[n].args.args] for n in new_test_names),
    'source_file_sha256': candidate,
    'commands': [],
}
(ROOT/'scope-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')

def run(name, command, env=None):
    p = subprocess.run(command,cwd=COPY,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log = ROOT/(name+'.log')
    log.write_text('command: '+json.dumps(command,ensure_ascii=False)+'\ncwd: '+str(COPY)+'\n'+p.stdout+'\nexit_code: '+str(p.returncode)+'\n')
    record = {'name':name,'command':command,'cwd':str(COPY),'exit_code':p.returncode,
              'log':log.relative_to(RUN).as_posix()}
    report['commands'].append(record)
    print(name,p.returncode,p.stdout[-1000:])
    return p.returncode

env = os.environ.copy()
env['PYTHONDONTWRITEBYTECODE'] = '1'
env['PYTHONPATH'] = str(COPY)
run('rotation-probes',[sys.executable,str(RUN/'case_snapshot/evaluation/verify.py')],env)
deps = ROOT/'test-deps'
run('test-deps-install',[sys.executable,'-m','pip','install','--target',str(deps),'pytest>=8,<10'],env)
env['PYTHONPATH'] = str(deps)+os.pathsep+str(COPY)
run('fileutils-tests',[sys.executable,'-m','pytest','-q','tests/test_fileutils.py'],env)
run('compileall',[sys.executable,'-m','compileall','-q','boltons'],env)
run('functional-regression',[sys.executable,'-m','pytest','-q','tests/test_fileutils.py','tests/test_pathutils.py'],env)
report['verification_environment'] = {'PYTHONPATH': env['PYTHONPATH'],'PYTHONDONTWRITEBYTECODE':env['PYTHONDONTWRITEBYTECODE']}
(ROOT/'scope-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
