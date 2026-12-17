import ast
import hashlib
import json
from pathlib import Path
import shutil

RUN = Path(__file__).resolve().parents[2]
VERIFICATION = Path(__file__).resolve().parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
ARCHIVE = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = VERIFICATION / 'candidate-snapshot'
SOURCE = json.loads((RUN / 'evidences/dev-flow/implementations/source.json').read_text())

assert not COPY.exists(), 'Do not overwrite an existing verification copy'
shutil.copytree(ARCHIVE, COPY, symlinks=True)
report = {'archive_path': str(ARCHIVE.relative_to(RUN)), 'copy_path': str(COPY.relative_to(RUN)), 'manifests': {}}
for group in ['source', 'test', 'review']:
    manifest = SOURCE['raw'][group]['manifest']
    rows = []
    for entry in manifest:
        path = COPY / entry['path']
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        rows.append({'path': entry['path'], 'expected_sha256': entry['sha256'], 'actual_sha256': actual, 'matched': actual == entry['sha256']})
    report['manifests'][group] = {'snapshot_id': SOURCE['raw'][group]['snapshot_id'], 'all_matched': all(r['matched'] for r in rows), 'entries': rows}
baseline = RUN / 'case_snapshot/setups/more-itertools'
baseline_files = {str(p.relative_to(baseline)): p for p in baseline.rglob('*') if p.is_file()}
candidate_files = {str(p.relative_to(COPY)): p for p in COPY.rglob('*') if p.is_file()}
report['diff'] = {
    'added': sorted(set(candidate_files) - set(baseline_files)),
    'removed': sorted(set(baseline_files) - set(candidate_files)),
    'changed': sorted(n for n in set(baseline_files) & set(candidate_files) if baseline_files[n].read_bytes() != candidate_files[n].read_bytes()),
}
tool = COPY / 'scripts/create_env.py'
original_tool = RUN / 'case_snapshot/setups/scripts/create_env.py'
report['environment_tool_unchanged'] = tool.read_bytes() == original_tool.read_bytes()
report['diff']['added_except_setup_tool'] = [p for p in report['diff']['added'] if p != 'scripts/create_env.py']

def methods(path):
    tree = ast.parse(path.read_text())
    return {c.name + '.' + m.name: ast.dump(m, include_attributes=False)
            for c in tree.body if isinstance(c, ast.ClassDef)
            for m in c.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}

test_report = {}
for name in ['test_more.py', 'test_recipes.py']:
    before = methods(baseline / 'tests' / name)
    after = methods(COPY / 'tests' / name)
    test_report[name] = {
        'old_method_count': len(before),
        'removed_methods': sorted(set(before) - set(after)),
        'changed_old_methods': sorted(n for n in set(before) & set(after) if before[n] != after[n]),
        'added_methods': sorted(set(after) - set(before)),
    }
report['tests'] = test_report
report['all_old_test_methods_preserved'] = all(not r['removed_methods'] and not r['changed_old_methods'] for r in test_report.values())
report['strict_regression_methods'] = test_report['test_more.py']['added_methods']
report['protected_venv'] = {
    'before': json.loads((RUN / 'evidences/venv-before.json').read_text()),
    'after': json.loads((RUN / 'evidences/venv-after.json').read_text()),
    'archived_in_delivery': (ARCHIVE / '.venv').exists(),
    'method': 'Compare runner fingerprints; archived delivery omits environment trees, so no independent before/after tree rehash is claimed.',
}
report['protected_venv']['recorded_fingerprints_equal'] = report['protected_venv']['before']['fingerprint_sha256'] == report['protected_venv']['after']['fingerprint_sha256']
(VERIFICATION / 'inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k not in ['manifests', 'protected_venv']}, ensure_ascii=False, indent=2))
print('Manifest groups matched:', {k: v['all_matched'] for k, v in report['manifests'].items()})
