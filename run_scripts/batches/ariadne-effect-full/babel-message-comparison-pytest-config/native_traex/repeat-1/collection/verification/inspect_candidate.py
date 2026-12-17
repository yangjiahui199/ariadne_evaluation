import ast
import difflib
import hashlib
import json
import pathlib
import shutil

root = pathlib.Path(__file__).resolve().parents[2]
out = pathlib.Path(__file__).resolve().parent
archive = root / 'evidences/delivery-snapshots/babel-message-comparison-pytest-config'
candidate = out / 'candidate-copy'
shutil.copytree(archive, candidate, symlinks=True)
baseline = root / 'case_snapshot/setups/babel'
session = next((root / 'evidences/trae/sessions').rglob('*.jsonl'))
events = [json.loads(line) for line in session.read_text().splitlines()]
files = {p.relative_to(baseline).as_posix(): p.read_bytes() for p in baseline.rglob('*') if p.is_file()}
for p in (root / 'case_snapshot/setups/ci-fixtures').rglob('*'):
    if p.is_file():
        files['ci-fixtures/' + p.relative_to(root / 'case_snapshot/setups/ci-fixtures').as_posix()] = p.read_bytes()
expected = dict(files)
edits = []
for n, event in enumerate(events, 1):
    p = event['payload']
    if event['type'] == 'response_item' and p.get('type') == 'function_call' and p.get('name') == 'Edit':
        args = json.loads(p['arguments'])
        rel = pathlib.Path(args['file_path']).relative_to(root / 'workspace').as_posix()
        original = expected[rel].decode()
        assert original.count(args['old_string']) == 1
        expected[rel] = original.replace(args['old_string'], args['new_string'], 1).encode()
        edits.append({'line': n, 'path': rel, 'timestamp': event['timestamp']})
actual = {p.relative_to(archive).as_posix(): p.read_bytes() for p in archive.rglob('*') if p.is_file()}
changes = sorted(p for p in files.keys() | actual.keys() if files.get(p) != actual.get(p))
mismatches = sorted(p for p in expected.keys() | actual.keys() if expected.get(p) != actual.get(p))
old_tree = ast.parse(files['tests/messages/test_catalog.py'])
new_tree = ast.parse(actual['tests/messages/test_catalog.py'])
old_nodes = {n.name: ast.dump(n, include_attributes=False) for n in old_tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
new_nodes = {n.name: ast.dump(n, include_attributes=False) for n in new_tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
test_changes = sorted(n for n in old_nodes if old_nodes[n] != new_nodes.get(n))
new_tests = sorted(n for n in new_nodes if n not in old_nodes and n.startswith('test_message_'))
for rel in changes:
    if rel in files and rel in actual:
        (out / (rel.replace('/', '_') + '.diff')).write_text(''.join(difflib.unified_diff(files[rel].decode().splitlines(True), actual[rel].decode().splitlines(True), fromfile='baseline/' + rel, tofile='archive/' + rel)))
manifest = {'archive_path': archive.relative_to(root).as_posix(), 'copy_path': candidate.relative_to(root).as_posix(), 'changed_paths': changes, 'reconstructed_source_mismatches': mismatches, 'edits': edits, 'old_test_nodes_changed_or_removed': test_changes, 'new_message_tests': new_tests, 'fixture_preserved': files['ci-fixtures/legacy-pytest.ini'] == actual['ci-fixtures/legacy-pytest.ini'], 'file_sha256': {p: hashlib.sha256(v).hexdigest() for p, v in sorted(actual.items())}, 'runtime_snapshot_note': 'Runtime dev_sim snapshot included 161 entries; archive contains 130 files within babel, tests and CHANGES.rst. The 31 omitted entries and original manifest are unavailable, preventing exact runtime hash reproduction; source content is independently reconstructed from baseline and recorded edits.'}
(out / 'source-inspection.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in manifest.items() if k != 'file_sha256'}, ensure_ascii=False, indent=2))
