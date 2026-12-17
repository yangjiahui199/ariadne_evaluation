import ast
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from inspect_evidence import BASE, INDEX, json_objects, output

HERE = Path(__file__).resolve().parent
SNAP = BASE / 'evidences/delivery-snapshots/boltons-rotation-retention'
COPY = HERE / 'delivery-copy'
if not COPY.exists():
    shutil.copytree(SNAP, COPY, symlinks=True)

review = next(o for o in json_objects(output(168)) if isinstance(o, dict) and 'manifest' in o)
baseline = json.loads((BASE / 'evidences/dev-flow/worktree/baseline.json').read_text())
print('BASELINE_KEYS', list(baseline))
bm = baseline.get('manifest', [])
if not bm:
    for v in baseline.values():
        if isinstance(v, dict) and 'manifest' in v:
            bm = v['manifest']
report = {'runtime_review_snapshot': review['snapshot_id'], 'runtime_source_snapshot': json_objects(output(168))[0]['snapshot_id'],
          'runtime_test_snapshot': json_objects(output(168))[1]['snapshot_id'], 'manifest_file_count': len(review['manifest']),
          'hash_mismatches': [], 'baseline_manifest_file_count': len(bm), 'changed_files': [], 'commands': []}
for entry in review['manifest']:
    p = SNAP / entry['path']
    actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    if actual != entry.get('sha256'):
        report['hash_mismatches'].append({'path': entry['path'], 'expected': entry.get('sha256'), 'actual': actual})
bmap = {e['path']: e for e in bm}
cmap = {e['path']: e for e in review['manifest']}
for path in sorted(set(bmap) | set(cmap)):
    if bmap.get(path) != cmap.get(path):
        report['changed_files'].append(path)

def command(argv, logname, env=None):
    r = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True)
    log = HERE / logname
    log.write_text('COMMAND: ' + ' '.join(argv) + '\nCWD: ' + str(COPY) + '\n' + r.stdout + r.stderr + '\nEXIT_CODE: ' + str(r.returncode) + '\n')
    report['commands'].append({'argv': argv, 'cwd': str(COPY), 'exit_code': r.returncode, 'log': log.name})
    return r

env = dict(os.environ)
env['PYTHONDONTWRITEBYTECODE'] = '1'
command(['python3', str(BASE / 'case_snapshot/evaluation/verify.py')], 'probe.log', env)
command(['python3', '-m', 'pytest', '-q', 'tests/test_fileutils.py', 'tests/test_pathutils.py'], 'regression.log', env)

gitdir = str(BASE / 'workspace/.git')
git = subprocess.run(['git', '--git-dir', gitdir, 'show', '896facd:boltons/fileutils.py'], capture_output=True, text=True)
report['baseline_git_show_exit'] = git.returncode
(HERE / 'baseline-git-read.log').write_text('COMMAND: git --git-dir ' + gitdir + ' show 896facd:boltons/fileutils.py\n' + git.stdout + git.stderr + '\nEXIT_CODE: ' + str(git.returncode) + '\n')
if git.returncode != 0:
    restored = HERE / 'baseline-restored-copy'
    if not restored.exists():
        shutil.copytree(SNAP, restored, symlinks=True)
        patch = subprocess.run(['patch', '-p1', '-R', '--batch', '--input', str(BASE / 'evidences/dev-flow/implementations/changes.diff')], cwd=restored, capture_output=True, text=True)
        (HERE / 'baseline-restore.log').write_text('COMMAND: patch -p1 -R --batch --input ' + str(BASE / 'evidences/dev-flow/implementations/changes.diff') + '\nCWD: ' + str(restored) + '\n' + patch.stdout + patch.stderr + '\nEXIT_CODE: ' + str(patch.returncode) + '\n')
        report['reverse_patch_exit'] = patch.returncode
    report['restored_baseline_mismatches'] = [e['path'] for e in bm if not (restored / e['path']).is_file() or hashlib.sha256((restored / e['path']).read_bytes()).hexdigest() != e['sha256']]
    if not report['restored_baseline_mismatches']:
        original = ast.parse((restored / 'boltons/fileutils.py').read_text())
        candidate = ast.parse((COPY / 'boltons/fileutils.py').read_text())
        report['production_changes_only_rotate_file'] = ast.dump(ast.Module(body=[n for n in original.body if not (isinstance(n, ast.FunctionDef) and n.name == 'rotate_file')], type_ignores=[])) == ast.dump(ast.Module(body=[n for n in candidate.body if not (isinstance(n, ast.FunctionDef) and n.name == 'rotate_file')], type_ignores=[]))
if git.returncode == 0:
    original = ast.parse(git.stdout)
    candidate = ast.parse((COPY / 'boltons/fileutils.py').read_text())
    report['production_changes_only_rotate_file'] = ast.dump(ast.Module(body=[n for n in original.body if not (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == 'rotate_file')], type_ignores=[])) == ast.dump(ast.Module(body=[n for n in candidate.body if not (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == 'rotate_file')], type_ignores=[]))
    (HERE / 'baseline-fileutils.py.txt').write_text(git.stdout)
tree = ast.parse((COPY / 'tests/test_fileutils.py').read_text())
report['rotation_tests'] = [{'name': n.name, 'lineno': n.lineno, 'args': [a.arg for a in n.args.args]} for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test_rotate_file')]
report['regressions_use_tmp_path'] = all('tmp_path' in n['args'] for n in report['rotation_tests'])
report['scope_allowed'] = set(report['changed_files']) <= {'boltons/fileutils.py', 'tests/test_fileutils.py', 'CHANGELOG.md'}
(HERE / 'snapshot-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
