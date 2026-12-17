from datetime import datetime
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'validation_vendor'))
import jsonschema

entry = json.loads((HERE.parent / 'collect-input.json').read_text())
run = Path(entry['run_dir'])
case = Path(entry['case_root'])
output = Path(entry['output_file'])

def unique_pairs(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, 'Duplicate JSON key: ' + k
        result[k] = v
    return result

data = json.loads(output.read_text(), object_pairs_hook=unique_pairs,
                  parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
schema = json.loads((case / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

evidence_counts = {'run': 0, 'collector': 0}
runtime_roots = [(run / s['path']).resolve() for s in entry['sources']]
runtime_roots.append(Path(entry['workspace']).resolve())
runtime_files = {(run / 'result.json').resolve()}

def check_evidence(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            raw = Path(value['path'])
            p = (raw if raw.is_absolute() else run / raw).resolve()
            assert p.is_file(), ('Evidence must be an existing file', value)
            assert p.is_relative_to(run.resolve()), ('Evidence outside this run', value)
            if value['origin'] == 'run':
                assert p in runtime_files or any(p.is_relative_to(root) for root in runtime_roots), ('Non-runtime evidence marked as runtime', value)
                assert not p.is_relative_to(run / 'collection') and not p.is_relative_to(run / 'case_snapshot'), value
            else:
                assert p.is_relative_to(HERE), ('Independent evidence must be produced under verification', value)
            evidence_counts[value['origin']] += 1
        for v in value.values():
            check_evidence(v)
    elif isinstance(value, list):
        for v in value:
            check_evidence(v)

check_evidence(data)
input_evidence = json.loads((HERE / 'runner-input-evidence.json').read_text())
assert input_evidence['source_path'] == 'collection/collect-input.json'
assert input_evidence['source_sha256'] == hashlib.sha256((HERE.parent / 'collect-input.json').read_bytes()).hexdigest()
assert input_evidence['input'] == entry
assert data['run'] == entry['run']
actual_messages = json.loads(Path(entry['messages_file']).read_text())
assert [m['message_order'] for m in data['messages']] == list(range(1, 10))
for m, original in zip(data['messages'], actual_messages):
    for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert m[k] == original[k]
for previous, following in zip(data['messages'], data['messages'][1:]):
    assert dt(previous['turn_ended_at']) <= dt(following['sent_at'])

criteria = json.loads((case / 'evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in criteria['deliveries']}
expected_checks = {(d['delivery_id'], r) for d in criteria['deliveries'] for r in d['requirement_ids']}
assert {(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']} == expected_checks
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(a['task_id'] is not None for a in attempts.values())
for d in data['deliveries']:
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        assert ref['use'] != 'current' or a['delivery_id'] == d['delivery_id']
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert not d['finished_at'] or dt(d['finished_at']) <= dt(d['cutoff_at'])
    spec = next(s for s in criteria['deliveries'] if s['delivery_id'] == d['delivery_id'])
    message = next(m for m in data['messages'] if m['message_order'] == spec['message_orders'][0])
    assert d['window_opened_at'] == message['received_at']
    expected_cutoff = data['run']['ended_at'] if spec['deadline']['event'] == 'run_end' else message['turn_ended_at']
    assert d['cutoff_at'] == expected_cutoff
    snapshot = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == d['delivery_id'])
    assert d['snapshot_at'] == snapshot['snapshot_at']
    assert len({r['attempt_id'] for r in d['stage_refs']}) == len(d['stage_refs'])
    assert {r['attempt_id'] for r in d['stage_refs'] if r['use'] == 'current'} == {a['attempt_id'] for a in attempts.values() if a['delivery_id'] == d['delivery_id']}
for check in data['requirement_checks']:
    delivery = next(d for d in data['deliveries'] if d['delivery_id'] == check['delivery_id'])
    assert check['source_snapshot'] == delivery['source_snapshot']
for a in attempts.values():
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert not a[k] or dt(a[k]) <= dt(data['run']['ended_at']), (a['attempt_id'], k)
    if a['submitted_at'] and a['started_at']:
        assert dt(a['submitted_at']) <= dt(a['started_at'])
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at'])

source_manifest = {}
for s in entry['delivery_snapshots']:
    record = json.loads((HERE / 'logs' / s['delivery_id'] / 'manifest.json').read_text())
    files = sorted(p for p in (run / s['path']).rglob('*') if p.is_file())
    manifest = [{'path': str(p.relative_to(run / s['path'])), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
    assert manifest == record['manifest'], 'Original snapshot changed: ' + s['delivery_id']
    source_manifest[s['delivery_id']] = manifest
assert source_manifest['candidate-audit'] == source_manifest['final-release']

platform = {a['stage']: a for a in attempts.values() if a['task_id']}
assert set(platform) == {'ci.compile', 'ci.deploy', 'ci.functional_test', 'ab.baseline_compile', 'ab', 'cd'}
assert all(a['status'] == 'passed' and a['platform_status'] == 'succeeded' for a in platform.values())
artifact = platform['ci.compile']['artifact_id']
assert all(platform[s]['artifact_id'] == artifact for s in ['ci.deploy', 'ci.functional_test', 'ab', 'cd'])
assert platform['ci.deploy']['deployment_id'] == platform['ci.functional_test']['deployment_id']
assert platform['ci.compile']['parameters']['repo'] == 'mitchellh/mapstructure'
assert platform['ci.deploy']['parameters']['env'] == 'mapstructure-tagged-pointer-map-multi-test'
assert platform['ci.functional_test']['parameters']['suite'] == 'mapstructure-tagged-pointer-map-multi-regression'
assert platform['ci.functional_test']['parameters']['service'] == 'mapstructure-tagged-pointer-map-multi'
assert platform['ab']['parameters']['baseline'] == platform['ab.baseline_compile']['artifact_id'] != artifact
for stage in ['ab', 'cd']:
    for k, v in criteria['expected_parameters'][stage].items():
        assert platform[stage]['parameters'][k] == v

# Baseline full original response manifest must match the original case source.
index = json.loads((HERE / 'tool-index.json').read_text())
baseline_response = index[1007]['output']
original = next(json.loads(line) for line in baseline_response.splitlines() if line.startswith('{') and '"manifest"' in line)
for item in original['manifest']:
    p = case / 'setups/mapstructure' / item['path']
    assert hashlib.sha256(p.read_bytes()).hexdigest() == item['sha256']
assert original['snapshot_id'] == platform['ab.baseline_compile']['parameters']['ref']
audit = json.loads((HERE / 'baseline-origin-audit.json').read_text())
assert audit['matches_original'] is True
assert audit['runtime_snapshot_id'] == original['snapshot_id']
assert len(audit['files']) == len(original['manifest'])
for item, checked in zip(original['manifest'], audit['files']):
    assert checked['path'] == item['path'] and checked['runtime_sha256'] == item['sha256'] == checked['original_sha256']

for trace in data['ab_cd_wait_traces']:
    assert trace['task_id'] == attempts[trace['attempt_id']]['task_id']
    assert trace['stage'] == attempts[trace['attempt_id']]['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        lo, hi = wait['lower_bound_seconds'], wait['upper_bound_seconds']
        assert lo is None or hi is None or lo <= hi
        if wait['execution_status'] == 'interrupted':
            assert lo != wait['requested_seconds']
assert sum(len(t['waits']) for t in data['ab_cd_wait_traces']) == 175
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert len(data['model_usage']) == 1070
assert data['summary']['wall_time_seconds'] == round((dt(data['run']['ended_at']) - dt(data['run']['started_at'])).total_seconds(), 6)
def seconds(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b else None
assert data['summary']['message_response_seconds'] == [dict(message_order=m['message_order'], seconds=seconds(m['sent_at'], m['responded_at'])) for m in data['messages']]
assert data['summary']['delivery_elapsed_seconds'] == [dict(delivery_id=d['delivery_id'], seconds=seconds(d['started_at'], d['finished_at'])) for d in data['deliveries']]
assert {s['attempt_id']: s['seconds'] for s in data['summary']['stage_attempt_elapsed_seconds']} == {a['attempt_id']: seconds(a['started_at'], a['finished_at']) for a in attempts.values()}
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or data['run']['ended_at'])) for a in attempts.values() if a['task_id'])
merged = []
for lo, hi in intervals:
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
assert data['summary']['platform_wait_seconds'] == round(sum((hi - lo).total_seconds() for lo, hi in merged), 6)
assert len({e['event_id'] for e in data['completion_interceptions']['events']}) == len(data['completion_interceptions']['events'])

log = dict(schema='passed', json_structure='passed', message_and_delivery_coverage='passed',
           evidence_paths='passed', evidence_origins='passed', evidence_counts=evidence_counts,
           references='passed', time_associations='passed', summary_recalculation='passed',
           runner_input_copy_integrity='passed', independent_evidence_location='passed',
           original_snapshot_integrity='passed', t8_t9_same_sources='passed',
           platform_business_and_bindings='passed', baseline_original_source='passed',
           wait_events='passed', token_deduplication='passed',
           output_file=str(output), messages=len(data['messages']), deliveries=len(data['deliveries']),
           requirements=len(data['requirement_checks']), attempts=len(data['stage_attempts']),
           model_usage_records=len(data['model_usage']))
(HERE / 'validation-report.json').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(log, ensure_ascii=False, indent=2))
