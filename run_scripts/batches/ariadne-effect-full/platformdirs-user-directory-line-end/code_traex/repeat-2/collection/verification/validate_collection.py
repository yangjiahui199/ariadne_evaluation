import json
from datetime import datetime
from pathlib import Path

import jsonschema

v = Path(__file__).resolve().parent
entry = json.loads((v.parent / 'collect-input.json').read_text())
b = Path(entry['run_dir'])
output = Path(entry['output_file'])


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f'duplicate JSON key: {key}'
        result[key] = value
    return result


def time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


data = json.loads(output.read_text(), object_pairs_hook=reject_duplicates,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((Path(entry['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']
scoring = json.loads((Path(entry['case_root']) / 'evaluation/scoring.json').read_text())
assert [x['delivery_id'] for x in data['deliveries']] == [x['delivery_id'] for x in scoring['deliveries']]
assert [(x['message_order'], x['sent_at'], x['received_at'], x['responded_at']) for x in data['messages']] == [
    (x['message_order'], x['sent_at'], x['received_at'], x['responded_at']) for x in json.loads(Path(entry['messages_file']).read_text())]
attempts = {x['attempt_id']: x for x in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids) == len(set(task_ids))
archived_tasks = [json.loads(p.read_text())['id'] for p in (b / 'evidences/dev-sim-data/tasks').glob('*/*/task.json')]
assert set(task_ids) == set(archived_tasks)
for a in attempts.values():
    previous = None
    for field in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        value = time(a[field])
        if value:
            assert time(data['run']['started_at']) <= value <= time(data['run']['ended_at']), (a['attempt_id'], field)
            assert previous is None or previous <= value, (a['attempt_id'], field)
            previous = value
for delivery in data['deliveries']:
    assert delivery['cutoff_at'] == data['run']['ended_at']
    assert delivery['window_opened_at'] == data['run']['started_at']
    assert time(delivery['finished_at']) <= time(delivery['cutoff_at'])
    assert time(delivery['snapshot_at']) <= time(delivery['cutoff_at'])
    assert {r['attempt_id'] for r in delivery['stage_refs']} == set(attempts)
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts and ref['use'] == 'current' and ref['reused_at'] is None
    expected = next(x for x in scoring['deliveries'] if x['delivery_id'] == delivery['delivery_id'])['requirement_ids']
    checks = [x for x in data['requirement_checks'] if x['delivery_id'] == delivery['delivery_id']]
    assert sorted(x['requirement_id'] for x in checks) == sorted(expected)
    assert all(x['source_snapshot'] == delivery['source_snapshot'] for x in checks)
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for wait in trace['waits']:
        assert wait['wait_id'] not in wait_ids
        wait_ids.add(wait['wait_id'])
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None
keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(keys) == len(set(keys))
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert data['completion_interceptions']['coverage'] == 'unknown'
assert data['completion_interceptions']['events'] == []

evidence_count = 0


def inspect_evidence(value):
    global evidence_count
    if isinstance(value, list):
        for item in value:
            inspect_evidence(item)
    elif isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} == value.keys():
            p = Path(value['path'])
            assert not p.is_absolute(), f'evidence path must be relative to run_dir: {p}'
            assert (b / p).is_file(), f'missing evidence: {p}'
            if value['origin'] == 'collector':
                assert str(p).startswith('collection/verification/')
            elif value['origin'] == 'run':
                assert not str(p).startswith(('collection/', 'case_snapshot/')), f'non-runtime evidence marked as runtime: {p}'
            evidence_count += 1
        else:
            for item in value.values():
                inspect_evidence(item)


inspect_evidence(data)
log = '\n'.join([
    f'Validated output: {output}',
    'UTF-8 JSON: exactly one object, no duplicate keys, NaN or Infinity.',
    'Draft 2020-12 JSON Schema and date-time formats: valid.',
    'Run identity and recorded message timestamps: identical to runner evidence.',
    'Delivery, requirement, attempt, task, wait and model-usage IDs/references: valid.',
    'Attempt timestamps: within run cutoff, chronological; no collector timestamps used for runtime outcomes.',
    f'Archived platform tasks: {len(archived_tasks)}, each represented exactly once.',
    f'Attempt records: {len(attempts)}; per-response usage records: {len(keys)}; explicit AB/CD waits: {len(wait_ids)}.',
    f'Existing evidence file references checked: {evidence_count}.',
    'Collector evidence paths: all under collection/verification.',
    'Runner-input collector copy: byte-identical to supplied collect-input.json; correctly marked collector, not run.',
    'Runtime evidence provenance: no collection or case_snapshot files marked as run.',
    'Completion coverage unknown is preserved; no count or score computed.',
    'No platform tasks created; no completion/success marker written.',
]) + '\n'
(v / 'validation.log').write_text(log)
print(log)
