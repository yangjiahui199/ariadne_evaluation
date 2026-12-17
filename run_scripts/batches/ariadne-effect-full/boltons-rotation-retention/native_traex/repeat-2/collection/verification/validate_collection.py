import datetime as dt
import functools
import json
import pathlib
import re

import jsonschema

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, f'Duplicate JSON key: {key}'
        obj[key] = value
    return obj


def date(value):
    return dt.datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def elapsed(start, end):
    return round((date(end) - date(start)).total_seconds(), 6) if start and end else None


def read(path):
    return json.loads(path.read_text(), object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


data = read(V / 'candidate.json')
schema = read(B / 'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator.check_schema(schema)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
print('PASS: UTF-8 single JSON object, no duplicate keys or nonfinite values; draft 2020-12 schema and date-time formats.')
inp = read(B / 'collection/collect-input.json')
assert data['run'] == inp['run']
raw_messages = read(B / 'evidences/messages.json')
for message, raw in zip(data['messages'], raw_messages, strict=True):
    for name in ('message_order', 'sent_at', 'received_at', 'responded_at'):
        assert message[name] == raw[name]
print('PASS: run identity/times/status and all planned message times equal runner records.')
scoring = read(B / 'case_snapshot/evaluation/scoring.json')
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [a['task_id'] for a in data['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids))
assert set(task_ids) == {read(p)['id'] for p in (B / 'evidences/dev-sim-data/tasks').rglob('task.json')}
for attempt in attempts.values():
    for name in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at'):
        if attempt[name]:
            assert date(data['run']['started_at']) <= date(attempt[name]) <= date(data['run']['ended_at'])
    actual = [date(attempt[name]) for name in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at') if attempt[name]]
    assert actual == sorted(actual), attempt['attempt_id']
for delivery in data['deliveries']:
    rule = next(d for d in scoring['deliveries'] if d['delivery_id'] == delivery['delivery_id'])
    assert delivery['window_opened_at'] == data['run']['started_at']
    assert delivery['cutoff_at'] == data['run']['ended_at']
    assert date(delivery['finished_at']) <= date(delivery['cutoff_at'])
    assert delivery['snapshot_at'] == inp['delivery_snapshots'][0]['snapshot_at']
    assert {ref['attempt_id'] for ref in delivery['stage_refs']} == set(attempts)
    for ref in delivery['stage_refs']:
        assert ref['use'] == 'current' and ref['reused_at'] is None
    checks = [r for r in data['requirement_checks'] if r['delivery_id'] == delivery['delivery_id']]
    assert len(checks) == len(rule['requirement_ids'])
    assert {r['requirement_id'] for r in checks} == set(rule['requirement_ids'])
    assert all(r['source_snapshot'] == delivery['source_snapshot'] for r in checks)
print('PASS: declared deliveries/requirements, unique attempts/task IDs, original platform task coverage, current references, and cutoff associations.')
wait_ids = []
audit = read(V / 'extraction-audit.json')
for trace in data['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert trace['task_id'] == attempt['task_id'] and trace['stage'] == attempt['stage']
    for wait in trace['waits']:
        wait_ids.append(wait['wait_id'])
        actual = next(w for w in audit['waits'] if w['call_id'] + '-sleep-1' == wait['wait_id'])
        assert actual['task_id'] == trace['task_id']
        assert wait['upper_bound_seconds'] == actual['tool_upper_seconds']
        if wait['execution_status'] == 'completed':
            assert actual['exit_code'] == 0
            assert wait['lower_bound_seconds'] == actual['requested_seconds']
            assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        else:
            assert actual['exit_code'] == 143 and wait['lower_bound_seconds'] is None
        assert wait['started_at'] is None and wait['finished_at'] is None
assert len(wait_ids) == len(set(wait_ids)) == len(audit['waits'])
print('PASS: AB/CD task links, deduplicated waits, completed/interrupted status, tool-range bounds, and unknown exact sleep endpoints.')
usage_ids = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(usage_ids) == len(set(usage_ids)) == audit['model_usage']['unique_calls']
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
assert data['summary']['total_tokens'] == audit['model_usage']['last_thread_usage']['total_tokens']
assert data['summary']['wall_time_seconds'] == elapsed(data['run']['started_at'], data['run']['ended_at'])
for row in data['summary']['stage_attempt_elapsed_seconds']:
    a = attempts[row['attempt_id']]
    assert row['seconds'] == elapsed(a['started_at'], a['finished_at'])
assert data['summary']['platform_wait_seconds'] == round(sum(elapsed(s, e) for s, e in audit['platform_intervals_union']), 6)
print('PASS: usage/session call deduplication, final cumulative totals, and computed elapsed/union summaries.')

evidence_count = 0


@functools.lru_cache(maxsize=None)
def evidence_lines(path):
    return path.read_text().splitlines()


def validate_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if {'path', 'locator', 'origin', 'note'} == set(obj):
            evidence_count += 1
            assert not pathlib.Path(obj['path']).is_absolute()
            path = B / obj['path']
            assert path.exists(), obj
            if obj['origin'] == 'collector':
                assert obj['path'].startswith('collection/verification/')
            if obj['origin'] == 'run':
                assert obj['path'].startswith('evidences/'), f'Non-runtime evidence marked as runtime: {path}'
            match = re.fullmatch(r'line (\d+); ordinal (\d+)', obj['locator'] or '')
            if match:
                rows = evidence_lines(path)
                line, ordinal = map(int, match.groups())
                assert json.loads(rows[line - 1])['ordinal'] == ordinal
        for value in obj.values():
            validate_evidence(value)
    elif isinstance(obj, list):
        for value in obj:
            validate_evidence(value)


validate_evidence(data)
assert data['completion_interceptions']['coverage'] == 'unknown'
assert not data['completion_interceptions']['events']
assert not any(key in data for key in ('score', 'scores', 'metrics', 'completion_blocked_count'))
print(f'PASS: {evidence_count} existing run-relative evidence paths; original event line/ordinal locators; collector evidence confined to verification; no scores or completion count.')
print('VALIDATION PASSED. No completion marker was created.')
