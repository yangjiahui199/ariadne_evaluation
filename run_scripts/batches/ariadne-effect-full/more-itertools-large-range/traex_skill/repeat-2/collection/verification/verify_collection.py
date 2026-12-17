import ast
import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
SNAPSHOT = RUN / INPUT['delivery_snapshots'][0]['path']
BASELINE = RUN / 'case_snapshot/setups/more-itertools'
COPY = HERE / 'candidate-source'
shutil.copytree(SNAPSHOT, COPY, dirs_exist_ok=True)
session = RUN / INPUT['sessions'][0]['path']
rows = [json.loads(line) for line in session.read_text().splitlines()]

def files(root):
    return {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file()}

original = files(BASELINE)
candidate = files(SNAPSHOT)
added = sorted(candidate.keys() - original.keys())
deleted = sorted(original.keys() - candidate.keys())
changed = sorted(p for p in original.keys() & candidate.keys()
                 if original[p].read_bytes() != candidate[p].read_bytes())
allowed = ['docs/versions.rst', 'more_itertools/more.py', 'tests/test_more.py']
replayed = {name: original[name].read_text() for name in allowed}
edits = []
for number, row in enumerate(rows, 1):
    p = row.get('payload', {})
    if p.get('type') != 'function_call' or p.get('name') != 'Edit':
        continue
    args = json.loads(p['arguments'])
    prefix = INPUT['workspace'] + '/'
    name = args['file_path'].removeprefix(prefix)
    if name not in allowed:
        continue
    outputs = [(i, x) for i, x in enumerate(rows, 1)
               if x['payload'].get('type') == 'function_call_output'
               and x['payload'].get('call_id') == p['call_id']]
    if not outputs or not outputs[0][1]['payload'].get('output', '').startswith('Successfully edited'):
        edits.append({'path': name, 'call_line': number, 'applied': False,
                      'result_line': outputs[0][0] if outputs else None})
        continue
    assert replayed[name].count(args['old_string']) == 1
    replayed[name] = replayed[name].replace(args['old_string'], args['new_string'], 1)
    edits.append({'path': name, 'call_line': number, 'result_line': outputs[0][0],
                  'applied': True, 'call_id': p['call_id']})

matches = {name: replayed[name] == candidate[name].read_text() for name in allowed}
assert all(matches.values())
def test_nodes(path):
    tree = ast.parse(path.read_text())
    return {f'{cls.name}.{node.name}': ast.dump(node, include_attributes=False)
            for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith('test')}
old_tests = test_nodes(original['tests/test_more.py'])
new_tests = test_nodes(candidate['tests/test_more.py'])
preserved = all(name in new_tests and new_tests[name] == data for name, data in old_tests.items())
scope = {
    'baseline_files': len(original), 'candidate_files': len(candidate),
    'added_files': added, 'deleted_files': deleted, 'changed_files': changed,
    'allowed_paths_only': not added and not deleted and set(changed) <= set(allowed),
    'successful_runtime_edits_reproduce_delivery': matches, 'runtime_edit_events': edits,
    'original_test_methods_preserved': preserved,
    'added_test_methods': sorted(new_tests.keys() - old_tests.keys()),
    'file_sha256': {name: hashlib.sha256(candidate[name].read_bytes()).hexdigest()
                    for name in sorted(candidate)},
    'source_identity_basis': 'The 39-file archive equals the case baseline plus successful runtime Edit events; the runtime snapshot returned 90d01f4c8bd782ed7ae57d41c33707d78f10b3840de9603f524e9854179525e8 after these edits, and no later project-source mutation appears in the archived session. This does not substitute the runner archive_tree_sha256 for a runtime source ID.',
}
(HERE / 'scope-inspection.json').write_text(json.dumps(scope, indent=2, ensure_ascii=False) + '\n')
with (HERE / 'source-diff.log').open('w') as log:
    for name in changed:
        log.writelines(difflib.unified_diff(original[name].read_text().splitlines(True),
                                          candidate[name].read_text().splitlines(True),
                                          fromfile='baseline/' + name, tofile='candidate/' + name))

commands = [
    ('case-probes', [sys.executable, str(RUN / 'case_snapshot/evaluation/verify.py')]),
    ('added-regression', [sys.executable, '-m', 'unittest', '-v',
                          'tests.test_more.NumericRangeTests.test_eq_and_hash_for_ranges_longer_than_sys_maxsize']),
]
results = []
for name, argv in commands:
    run = subprocess.run(argv, cwd=COPY, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, timeout=120)
    log = HERE / (name + '.log')
    log.write_text('cwd: collection/verification/candidate-source\ncommand: ' +
                   ' '.join(argv) + '\n' + run.stdout + '\nexit_code: ' + str(run.returncode) + '\n')
    results.append({'name': name, 'argv': argv, 'cwd': str(COPY.relative_to(RUN)),
                    'exit_code': run.returncode, 'log': str(log.relative_to(RUN))})
(HERE / 'verification-results.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps({'scope_passed': scope['allowed_paths_only'],
                  'runtime_edits_match': matches, 'original_tests_preserved': preserved,
                  'verification_results': results}, indent=2))
