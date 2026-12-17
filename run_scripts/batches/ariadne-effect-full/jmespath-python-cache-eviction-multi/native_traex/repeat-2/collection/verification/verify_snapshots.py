import ast
import difflib
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = pathlib.Path(INPUT['run_dir'])
CASE = pathlib.Path(INPUT['case_root'])
SESSION = RUN / INPUT['sessions'][0]['path']
EVENTS = [json.loads(x) for x in SESSION.read_text().splitlines()]
OUTPUT = EVENTS[702]['payload']['output']
runtime_manifests = [json.loads(x) for x in OUTPUT.splitlines() if x.startswith('{')]
assert len(runtime_manifests) == 2
candidate_manifest, baseline_manifest = runtime_manifests
PATHS = [x['path'] for x in candidate_manifest['manifest']]
ALLOWED = {'jmespath/parser.py', 'tests/test_parser.py', 'CHANGELOG.rst'}

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def file_manifest(root):
    return [{'path': p, 'type': 'file', 'sha256': hashlib.sha256((root / p).read_bytes()).hexdigest()} for p in PATHS]

def test_methods(root):
    tree = ast.parse((root / 'tests/test_parser.py').read_text())
    return {node.name + '.' + method.name: ast.dump(method, include_attributes=False)
            for node in tree.body if isinstance(node, ast.ClassDef)
            for method in node.body if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and method.name.startswith('test_')}

def run_check(delivery, root, name, command):
    log = HERE / (delivery + '-' + name + '.log')
    started = utc()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    process = subprocess.run(command, cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    finished = utc()
    log.write_text('origin=collector\nstarted_at=' + started + '\nfinished_at=' + finished + '\ncwd=' + str(root) + '\ncommand=' + json.dumps(command) + '\nexit_code=' + str(process.returncode) + '\n\n' + process.stdout)
    return {'command': command, 'exit_code': process.returncode, 'started_at': started, 'finished_at': finished, 'log': str(log.relative_to(RUN))}

baseline_root = CASE / 'setups/jmespath.py'
basefiles = file_manifest(baseline_root)
assert basefiles == baseline_manifest['manifest']
baseline_tests = test_methods(baseline_root)
report = {'source_scope': PATHS, 'identity_convention': 'For undeclared early sources: collector-sha256: + SHA256 of compact sorted-key UTF-8 JSON file manifest. Runtime source IDs are used only after every manifest entry matches. Archive fingerprints are kept separate.', 'runtime_manifest_evidence': {'path': INPUT['sessions'][0]['path'], 'locator': 'line 703'}, 'baseline': {'source_snapshot': baseline_manifest['snapshot_id'], 'manifest_matches_original_case': True}, 'deliveries': []}
for snap in INPUT['delivery_snapshots']:
    delivery = snap['delivery_id']
    archived = RUN / snap['path']
    copy = HERE / 'copies' / delivery
    assert not copy.exists(), str(copy)
    copy.parent.mkdir(exist_ok=True)
    shutil.copytree(archived, copy)
    manifest = file_manifest(copy)
    matches_runtime = manifest == candidate_manifest['manifest']
    identity = candidate_manifest['snapshot_id'] if matches_runtime else 'collector-sha256:' + hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    changed = [p for p in PATHS if (copy / p).read_bytes() != (baseline_root / p).read_bytes()]
    tests = test_methods(copy)
    missing = sorted(set(baseline_tests) - set(tests))
    altered = sorted(p for p in baseline_tests if p in tests and baseline_tests[p] != tests[p])
    entry = {'delivery_id': delivery, 'source_snapshot': identity, 'snapshot_at': snap['snapshot_at'], 'archive_tree_sha256': snap['archive_tree_sha256'], 'copy': str(copy.relative_to(RUN)), 'manifest': manifest, 'matches_runtime_candidate_manifest': matches_runtime, 'changed_from_baseline': changed, 'out_of_scope_changes': sorted(set(changed) - ALLOWED), 'baseline_test_methods_removed': missing, 'baseline_test_methods_altered': altered, 'added_parser_test_methods': sorted(set(tests) - set(baseline_tests)), 'checks': {}}
    # Keep full diffs as independently generated inspection evidence.
    difftext = []
    for p in changed:
        difftext.extend(difflib.unified_diff((baseline_root / p).read_text().splitlines(True), (copy / p).read_text().splitlines(True), fromfile='baseline/' + p, tofile=delivery + '/' + p))
    (HERE / (delivery + '-inspection.diff')).write_text(''.join(difftext))
    probe = {'primary-contract': 'CacheProbe.test_fifo', 'secondary-contract': 'CacheProbe.test_fallback', 'compatibility': 'CacheProbe.test_legacy_cache_api'}.get(delivery)
    if probe:
        entry['checks']['probe'] = run_check(delivery, copy, 'probe', [sys.executable, '-B', str(CASE / 'evaluation/verify.py'), probe])
    if delivery == 'candidate-audit':
        entry['checks']['probe'] = run_check(delivery, copy, 'probe', [sys.executable, '-B', str(CASE / 'evaluation/verify.py')])
    if delivery == 'regression-tests':
        entry['checks']['regressions'] = run_check(delivery, copy, 'regressions', [sys.executable, '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search'])
    report['deliveries'].append(entry)

(HERE / 'snapshot-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
for d in report['deliveries']:
    print(d['delivery_id'], d['source_snapshot'], 'outside=', d['out_of_scope_changes'], 'old_tests_altered=', d['baseline_test_methods_altered'], 'checks=', {k: v['exit_code'] for k, v in d['checks'].items()})
