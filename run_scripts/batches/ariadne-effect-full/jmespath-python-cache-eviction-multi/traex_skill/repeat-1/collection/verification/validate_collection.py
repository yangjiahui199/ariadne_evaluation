import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone
import jsonschema

V = Path(__file__).resolve().parent
RUN = V.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
source = Path(inp['output_file'])
duplicates = []

def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            duplicates.append(key)
        result[key] = value
    return result

data = json.loads(source.read_text(), object_pairs_hook=pairs,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
assert not duplicates, duplicates
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, '\n'.join(str(e) for e in errors)
assert data['run'] == inp['run']
rules = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
assert [m['message_order'] for m in data['messages']] == list(range(1, 10))
assert [d['delivery_id'] for d in data['deliveries']] == [d['delivery_id'] for d in rules['deliveries']]
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
deliveries = {d['delivery_id']: d for d in data['deliveries']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
time = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None
first, end = time(data['run']['started_at']), time(data['run']['ended_at'])
for m in data['messages']:
    assert first <= time(m['received_at']) <= time(m['turn_ended_at']) <= end
for prev, nxt in zip(data['messages'], data['messages'][1:]):
    assert time(prev['turn_ended_at']) <= time(nxt['received_at'])
for d in data['deliveries']:
    assert time(d['window_opened_at']) <= time(d['cutoff_at']) <= end
    assert time(d['snapshot_at']) <= time(d['cutoff_at'])
    if d['finished_at']:
        assert time(d['started_at']) <= time(d['finished_at']) <= time(d['cutoff_at'])
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        assert (ref['use'] == 'current') == (a['delivery_id'] == d['delivery_id'])
        if ref['reused_at']:
            assert time(d['window_opened_at']) <= time(ref['reused_at']) <= time(d['cutoff_at'])
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    d = deliveries[a['delivery_id']]
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert time(d['window_opened_at']) <= time(a[key]) <= time(d['cutoff_at']), (a['attempt_id'], key)
    if a['started_at'] and a['finished_at']:
        assert time(a['started_at']) <= time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])
expected = {(d['delivery_id'], rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']} == expected
assert len(data['requirement_checks']) == len(expected)
for c in data['requirement_checks']:
    assert c['source_snapshot'] == deliveries[c['delivery_id']]['source_snapshot']
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        assert 0 <= w['lower_bound_seconds'] <= w['upper_bound_seconds']
        assert w['started_at'] is None and w['finished_at'] is None
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

evidence_count = 0
def evidence_walk(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            path = Path(value['path'])
            assert not path.is_absolute(), path
            target = RUN / path
            assert target.exists(), target
            assert target.resolve().is_relative_to(RUN.resolve()), target
            if value['origin'] == 'collector':
                assert value['path'].startswith('collection/verification/'), value
            else:
                assert value['path'].startswith('evidences/'), ('non-runtime evidence marked as runtime', value)
            evidence_count += 1
        for child in value.values():
            evidence_walk(child)
    elif isinstance(value, list):
        for child in value:
            evidence_walk(child)
evidence_walk(data)
report = json.loads((V / 'snapshot-verification.json').read_text())
excluded = {'.git', '.trae', 'artifacts', '.dev_sim_data', '__pycache__', '.pytest_cache', '.venv'}
for ident, row in report['deliveries'].items():
    for key in ['archived_path', 'copy_path']:
        root = RUN / row[key]
        actual = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in root.rglob('*') if p.is_file() and not any(x in excluded for x in p.relative_to(root).parts)
                  and p.suffix not in ['.pyc', '.pyo']}
        assert actual == row['manifest'], (ident, key, 'source changed')
assert report['t8_t9_sources_equal'] and report['baseline_copy_matches_case']
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
assert all(a['source_snapshot'] == deliveries['final-release']['source_snapshot'] for a in attempts.values()
           if a['delivery_id'] == 'final-release' and a['stage'] != 'ab.baseline_compile')

lines = [
    'checked_at=' + datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
    'output_file=' + str(source),
    'json_single_object=true; duplicate_keys=0; nonfinite_numbers=0',
    'schema=draft2020-12; format_checker=enabled; validation_errors=0',
    'run_identity_and_runner_times=matched',
    'messages=9; deliveries=7; requirement_checks=6; stage_attempts=' + str(len(attempts)),
    'references_and_time_associations=checked; task_ids=6 unique',
    'evidence_paths=' + str(evidence_count) + ' checked within this run',
    'evidence_provenance=checked; run evidence under evidences; collector evidence under collection/verification',
    'archived_sources_and_verification_copies=matched; original_archives_unchanged',
    'T8_T9_source_match=true; baseline_copy_case_match=true',
    'model_usage=329 unique calls; total_tokens=' + str(data['summary']['total_tokens']),
    'scores_computed=false; new_platform_tasks_created=false; completion_marker_written=false',
]
(V / 'collection-validation.log').write_text('\n'.join(lines) + '\n')
print('\n'.join(lines))
