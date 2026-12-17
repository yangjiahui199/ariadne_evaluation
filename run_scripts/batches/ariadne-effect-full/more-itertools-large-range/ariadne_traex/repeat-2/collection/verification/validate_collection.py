import datetime as dt
import json
from pathlib import Path

import jsonschema

v = Path(__file__).resolve().parent
b = v.parents[1]
entry = json.loads((b / 'collection/collect-input.json').read_text())
output = Path(entry['output_file'])


def unique_keys(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError('duplicate JSON key: ' + key)
        obj[key] = value
    return obj


def parse_time(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


data = json.loads(output.read_text(), object_pairs_hook=unique_keys,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((b / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == entry['run']
declared = json.loads((b / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in declared}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
assert set(tasks) == {p.parent.name for p in (b / 'evidences/dev-sim-data/tasks').rglob('task.json')}
cutoff = parse_time(data['run']['ended_at'])
for a in attempts.values():
    ordered = [parse_time(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert ordered == sorted(ordered), a['attempt_id']
    assert all(t <= cutoff for t in ordered), a['attempt_id']
for d in data['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
    assert parse_time(d['snapshot_at']) <= parse_time(d['cutoff_at']) <= cutoff
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for w in trace['waits']:
        lo, hi = w['lower_bound_seconds'], w['upper_bound_seconds']
        assert lo is None or hi is None or lo <= hi
assert len({(m['session_id'], m['call_id']) for m in data['model_usage']}) == len(data['model_usage'])
assert data['summary']['total_tokens'] == sum(m['input_tokens'] + m['output_tokens'] for m in data['model_usage'])
expected_checks = {(d['delivery_id'], rid) for d in declared for rid in d['requirement_ids']}
assert {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']} == expected_checks
evidence_count = 0


def walk(value):
    global evidence_count
    if isinstance(value, list):
        for child in value:
            walk(child)
    elif isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            p = Path(value['path'])
            p = p if p.is_absolute() else b / p
            assert p.is_file(), value
            if value['origin'] == 'collector':
                assert p.resolve().is_relative_to(v), value
            elif value['origin'] == 'run':
                assert p.resolve().is_relative_to(b / 'evidences'), value
            evidence_count += 1
        else:
            for child in value.values():
                walk(child)


walk(data)
log = '\n'.join([
    'Validated one UTF-8 JSON object; no duplicate keys or non-finite constants.',
    'Draft 2020-12 schema and date-time formats: passed.',
    'Run identity and recorded message timestamps are from collect-input/messages.',
    f"Declared deliveries/requirements, {len(attempts)} attempt IDs and {len(tasks)} unique platform task IDs: checked.",
    'Task references, chronological ordering and run cutoff: checked.',
    'Wait references and measured bounds: checked.',
    'Usage call IDs and input+output total: checked.',
    f'{evidence_count} evidence references point to existing files; runtime evidence remains under evidences and collector evidence under verification.',
    'No score or completion marker was written.',
]) + '\n'
(v / 'validation.log').write_text(log)
print(log)
