import hashlib
import json
import pathlib
import shutil
import subprocess
import datetime
import difflib

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
CASE = RUN / 'case_snapshot'
CAND = json.loads((RUN / 'evidences/dev-flow/ci-tests/candidate_snapshot.json').read_text())
BASE = json.loads((RUN / 'evidences/dev-flow/ci-tests/baseline_snapshot.json').read_text())
PATHS = [e['path'] for e in CAND['manifest']]
def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(p):
    return [{'path': f, 'type': 'file', 'sha256': sha(p / f)} for f in PATHS]
def command(did, cwd, label, args):
    logfile = HERE / (did + '-' + label + '.log')
    start = stamp()
    with logfile.open('w') as log:
        log.write('COLLECTOR independent verification\nCWD: ' + str(cwd) + '\nCOMMAND: ' + json.dumps(args) + '\nSTART: ' + start + '\n')
        log.flush()
        result = subprocess.run(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT)
        end = stamp()
        log.write('\nEXIT_CODE: ' + str(result.returncode) + '\nEND: ' + end + '\n')
    return {'command': args, 'cwd': str(cwd.relative_to(RUN)), 'exit_code': result.returncode,
            'started_at': start, 'finished_at': end, 'path': str(logfile.relative_to(RUN))}

report = {'source_scope': PATHS, 'excluded': ['.vscode', 'build', '.git', '.trae', 'artifacts', '.dev_sim_data', '__pycache__', '*.so', '*.pyc'],
          'fingerprint_policy': 'Exact runtime candidate manifest path scope; sha256 of canonical JSON manifest for independently identified early snapshots. Runtime snapshot_id reused only when all manifest entries match.',
          'baseline_matches_case': manifest(CASE / 'setups/simplejson') == BASE['manifest'],
          'deliveries': {}}
previous = CASE / 'setups/simplejson'
for snapshot in INPUT['delivery_snapshots']:
    did = snapshot['delivery_id']
    source = RUN / snapshot['path']
    m = manifest(source)
    matches_runtime = m == CAND['manifest']
    sid = CAND['snapshot_id'] if matches_runtime else 'collector-source-sha256:' + hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    item = {'source_snapshot': sid, 'manifest': m, 'matches_runtime_candidate_manifest': matches_runtime,
            'changed_from_baseline': [e['path'] for e, b in zip(m, BASE['manifest']) if e != b],
            'changed_from_previous': [f for f in PATHS if sha(source / f) != sha(previous / f)], 'commands': []}
    diff = []
    for f in item['changed_from_baseline']:
        diff += list(difflib.unified_diff((CASE / 'setups/simplejson' / f).read_text().splitlines(True),
                                       (source / f).read_text().splitlines(True), fromfile='baseline/' + f, tofile=did + '/' + f))
    (HERE / (did + '-source.diff')).write_text(''.join(diff))
    if did in ['primary-contract', 'secondary-contract', 'compatibility', 'regression-tests', 'candidate-audit']:
        copy = HERE / 'copies' / did
        if copy.exists():
            raise RuntimeError('Verification copy already exists: ' + str(copy))
        shutil.copytree(source, copy)
        if did != 'primary-contract':
            item['commands'].append(command(did, copy, 'build', ['python3', 'setup.py', 'build_ext', '--inplace']))
            item['commands'].append(command(did, copy, 'native-origin', ['python3', '-B', '-c',
                'import pathlib, simplejson, simplejson._speedups as sp; root=pathlib.Path.cwd().resolve(); p=pathlib.Path(sp.__file__).resolve(); print("simplejson:", simplejson.__file__); print("C_EXTENSION:", p); assert p.is_relative_to(root); assert simplejson.encoder.c_make_encoder is not None']))
        probes = {'primary-contract': 'DecimalProbe.test_python_policy', 'secondary-contract': 'DecimalProbe.test_native_policy', 'compatibility': 'DecimalProbe.test_finite_precision', 'candidate-audit': None}
        if did in probes:
            args = ['python3', '-B', str(CASE / 'evaluation/verify.py')]
            if probes[did]:
                args.append(probes[did])
            item['commands'].append(command(did, copy, 'probe', args))
        if did == 'regression-tests':
            item['commands'].append(command(did, copy, 'discover', ['python3', '-m', 'unittest', 'discover', '-s', 'simplejson/tests', '-v']))
            trace = '''import unittest, simplejson, simplejson.tests.test_decimal as d, json
original = simplejson._toggle_speedups
events = []
active = [None]
def toggle(enabled):
    original(enabled)
    events.append({'test': active[0], 'requested_native': enabled, 'native_loaded': simplejson.encoder.c_make_encoder is not None})
simplejson._toggle_speedups = toggle
class Result(unittest.TextTestResult):
    def startTest(self, test):
        active[0] = test.id()
        super().startTest(test)
suite = unittest.TestLoader().loadTestsFromModule(d)
r = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
print('BACKEND_TRACE_JSON:', json.dumps(events))
assert r.wasSuccessful()
for cls in [d.TestDecimalNonFinite, d.TestDecimalFinitePrecision]:
    for name in unittest.TestLoader().getTestCaseNames(cls):
        tid = cls.__module__ + '.' + cls.__name__ + '.' + name
        assert any(e['test'] == tid and e['requested_native'] and e['native_loaded'] for e in events), tid
        assert any(e['test'] == tid and not e['requested_native'] and not e['native_loaded'] for e in events), tid
print('ALL_NEW_DECIMAL_TESTS_EXECUTED_WITH_BOTH_BACKENDS')
'''
            item['commands'].append(command(did, copy, 'backend-trace', ['python3', '-B', '-c', trace]))
        item['source_unchanged_after_verification'] = manifest(copy) == m
    report['deliveries'][did] = item
    previous = source
(HERE / 'snapshot-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
for did, item in report['deliveries'].items():
    print(did, item['source_snapshot'], item['changed_from_previous'], [(c['path'], c['exit_code']) for c in item['commands']])
print('baseline_matches_case', report['baseline_matches_case'])
