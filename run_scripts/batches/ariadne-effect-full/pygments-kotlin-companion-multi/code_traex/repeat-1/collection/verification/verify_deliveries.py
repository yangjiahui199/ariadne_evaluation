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
R = V.parents[1]
I = json.loads((R / 'collection/collect-input.json').read_text())
C = Path(I['case_root'])
BASE = C / 'setups/pygments'

def manifest(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

results = {}
baseline = manifest(BASE)
for snap in I['delivery_snapshots']:
    did = snap['delivery_id']
    src = R / snap['path']
    dst = V / 'copies' / did
    shutil.copytree(src, dst, dirs_exist_ok=True)
    before = manifest(src)
    assert before == manifest(dst)
    changes = sorted(p for p in before if baseline.get(p) != before[p])
    added = sorted(set(before) - set(baseline))
    removed = sorted(set(baseline) - set(before))
    source_files = ['pygments/lexers/jvm.py', 'CHANGES']
    test_files = ['tests/test_regexlexer.py', 'tests/examplefiles/kotlin/example.kt',
                  'tests/examplefiles/kotlin/example.kt.output']
    result = {'archive_path': snap['path'], 'copy_path': str(dst.relative_to(R)),
              'copied_files': len(before), 'copy_matches_archive': True,
              'source_file_sha256': {p: before[p] for p in source_files},
              'test_file_sha256': {p: before[p] for p in test_files},
              'manifest': before, 'changed_from_case_baseline': changes,
              'added_from_case_baseline': added, 'removed_from_case_baseline': removed,
              'commands': []}
    diff = ''.join(difflib.unified_diff((BASE/'pygments/lexers/jvm.py').read_text().splitlines(True),
                                      (src/'pygments/lexers/jvm.py').read_text().splitlines(True),
                                      fromfile='case-baseline/jvm.py', tofile=did+'/jvm.py'))
    (V / (did + '.jvm.diff')).write_text(diff)
    result['jvm_diff'] = diff
    test_tree = ast.parse((src/'tests/test_regexlexer.py').read_text())
    old_tree = ast.parse((BASE/'tests/test_regexlexer.py').read_text())
    funcs = {n.name: ast.dump(n, include_attributes=False) for n in test_tree.body if isinstance(n, ast.FunctionDef)}
    old_funcs = {n.name: ast.dump(n, include_attributes=False) for n in old_tree.body if isinstance(n, ast.FunctionDef)}
    result['old_tests_unchanged'] = all(funcs.get(k) == v for k, v in old_funcs.items())
    result['new_test_names'] = sorted(set(funcs)-set(old_funcs))
    result['changes_excerpt'] = '\n'.join((src/'CHANGES').read_text().splitlines()[30:48])
    selected = {
        'primary-contract': ['KotlinProbe.test_anonymous_brace'],
        'secondary-contract': ['KotlinProbe.test_following_declarations'],
        'compatibility': ['KotlinProbe.test_named_compat'],
        'candidate-audit': []}
    commands = []
    if did in selected:
        commands.append(['python3', '-B', str(C/'evaluation/verify.py'), *selected[did]])
    if did == 'regression-tests':
        commands.append(['python3', '-B', '-m', 'pytest', '-vv', '-p', 'no:cacheprovider', 'tests/test_regexlexer.py'])
    for number, cmd in enumerate(commands, 1):
        env = dict(os.environ, PYTHONPATH='.', PYTHONDONTWRITEBYTECODE='1')
        started = now()
        process = subprocess.run(cmd, cwd=dst, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        finished = now()
        log = V / (did + '-verify-' + str(number) + '.log')
        log.write_text('CWD: ' + str(dst) + '\nCOMMAND: ' + json.dumps(cmd) +
                       '\nSTARTED_AT: '+started+'\n' + process.stdout +
                       '\nFINISHED_AT: '+finished+'\nEXIT_CODE: '+str(process.returncode)+'\n')
        result['commands'].append({'command': cmd, 'started_at': started, 'finished_at': finished,
                                   'exit_code': process.returncode, 'log': str(log.relative_to(R))})
    assert manifest(src) == before, 'Original snapshot changed'
    results[did] = result
    print(did, 'changed', changes, 'commands', [x['exit_code'] for x in result['commands']], flush=True)
results['release_identity'] = {
    'all_archived_source_files_equal': results['candidate-audit']['manifest'] == results['final-release']['manifest'],
    'source_scope_equal': results['candidate-audit']['source_file_sha256'] == results['final-release']['source_file_sha256'],
    'test_scope_equal': results['candidate-audit']['test_file_sha256'] == results['final-release']['test_file_sha256']}
(V/'independent-inspection.json').write_text(json.dumps(results, ensure_ascii=False, indent=2)+'\n')
