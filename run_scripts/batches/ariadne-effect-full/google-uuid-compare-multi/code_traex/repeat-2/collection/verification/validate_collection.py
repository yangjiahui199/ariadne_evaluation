import collections
import datetime
import json
import pathlib
import sys

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'python-deps'))
import jsonschema

o = json.loads((V / 'candidate.json').read_text())
s = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
errors = list(jsonschema.Draft202012Validator(s, format_checker=jsonschema.FormatChecker()).iter_errors(o))
aids = {a['attempt_id']: a for a in o['stage_attempts']}
assert len(aids) == len(o['stage_attempts'])
assert len(o['messages']) == 9 and len(o['deliveries']) == 7 and len(o['requirement_checks']) == 6
missing = []
origin_issues = []
evidence_count = 0
def visit(x):
    global evidence_count
    if isinstance(x, dict):
        if {'path', 'locator', 'origin', 'note'} <= x.keys():
            evidence_count += 1
            p = pathlib.Path(x['path'])
            p = p if p.is_absolute() else B / p
            p = p.resolve()
            if not p.exists():
                missing.append(x)
            if x['origin'] == 'collector' and not p.is_relative_to(V):
                origin_issues.append({'path': x['path'], 'reason': 'collector evidence outside verification directory'})
            if x['origin'] == 'run' and not (p.is_relative_to(B / 'evidences') or p == B / 'result.json'):
                origin_issues.append({'path': x['path'], 'reason': 'evidence is not an original archived run source'})
        for z in x.values():
            visit(z)
    elif isinstance(x, list):
        for z in x:
            visit(z)
visit(o)
parse = lambda t: datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
end = parse(o['run']['ended_at'])
issues = []
for a in o['stage_attempts']:
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k] and parse(a[k]) > end:
            issues.append((a['attempt_id'], k, 'after run end'))
    if a['finished_at'] and a['result_observed_at'] and parse(a['finished_at']) > parse(a['result_observed_at']):
        issues.append((a['attempt_id'], 'observed before finish'))
for d in o['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in aids
        a = aids[ref['attempt_id']]
        if ref['use'] == 'current':
            assert a['delivery_id'] == d['delivery_id']
        if ref['reused_at'] and parse(ref['reused_at']) > parse(d['cutoff_at']):
            issues.append((d['delivery_id'], 'reuse after cutoff'))
    if d['finished_at'] and parse(d['finished_at']) > parse(d['cutoff_at']):
        issues.append((d['delivery_id'], 'finish after cutoff'))
for w in o['ab_cd_wait_traces']:
    assert w['attempt_id'] in aids and aids[w['attempt_id']]['task_id'] == w['task_id']
    for z in w['waits']:
        assert z['lower_bound_seconds'] <= z['upper_bound_seconds']
keys = [(r['session_id'], r['call_id']) for r in o['model_usage']]
assert len(keys) == len(set(keys))
entry = json.loads((B / 'collection/collect-input.json').read_text())
archived_entry = json.loads((B / 'evidences/collect-input.json').read_text())
criteria = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
recorded_messages = json.loads((B / 'evidences/messages.json').read_text())
assert o['run'] == entry['run'] == archived_entry['run']
assert entry['delivery_snapshots'] == archived_entry['delivery_snapshots']
assert [m['message_order'] for m in o['messages']] == list(range(1, 10))
for actual, recorded in zip(o['messages'], recorded_messages):
    for key in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert actual[key] == recorded[key], (key, actual['message_order'])
for previous, following in zip(o['messages'], o['messages'][1:]):
    assert parse(previous['turn_ended_at']) <= parse(following['sent_at'])
delivery_defs = {d['delivery_id']: d for d in criteria['deliveries']}
delivery_records = {d['delivery_id']: d for d in o['deliveries']}
assert len(delivery_records) == len(o['deliveries']) and delivery_records.keys() == delivery_defs.keys()
bindings = json.loads((V / 'snapshot-binding.json').read_text())['deliveries']
for did, d in delivery_records.items():
    definition = delivery_defs[did]
    order = definition['message_orders'][0]
    message = o['messages'][order-1]
    snapshot = next(s for s in entry['delivery_snapshots'] if s['delivery_id'] == did)
    assert d['window_opened_at'] == message['received_at']
    assert d['cutoff_at'] == (o['run']['ended_at'] if definition['deadline']['event'] == 'run_end' else message['turn_ended_at'])
    assert d['snapshot_at'] == snapshot['snapshot_at']
    assert d['source_snapshot'] == bindings[did]['source_snapshot']
    assert len({r['attempt_id'] for r in d['stage_refs']}) == len(d['stage_refs'])
expected_checks = {(d['delivery_id'], rid) for d in criteria['deliveries'] for rid in d['requirement_ids']}
actual_checks = [(r['delivery_id'], r['requirement_id']) for r in o['requirement_checks']]
assert len(actual_checks) == len(set(actual_checks)) and set(actual_checks) == expected_checks
for r in o['requirement_checks']:
    assert r['source_snapshot'] == delivery_records[r['delivery_id']]['source_snapshot']
task_ids = [a['task_id'] for a in o['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids))
order_delivery = {d['message_orders'][0]: d['delivery_id'] for d in criteria['deliveries']}
for a in o['stage_attempts']:
    assert a['delivery_id'] == order_delivery.get(a['message_order'])
    times = [parse(a[k]) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert times == sorted(times), a['attempt_id']
    if a['task_id']:
        task_path = next((B / 'evidences/dev-sim-data/tasks').glob(f'*/{a["task_id"]}/task.json'))
        task = json.loads(task_path.read_text())
        assert a['submitted_at'] == task['created_at']
        for key, value in task['parameters'].items():
            assert a['parameters'][key] == value, (a['attempt_id'], key)
for w in o['ab_cd_wait_traces']:
    assert w['stage'] == aids[w['attempt_id']]['stage']
    assert len({z['wait_id'] for z in w['waits']}) == len(w['waits'])
runtime_usage = {}
for session in entry['sessions']:
    for line in (B / session['path']).read_text().splitlines():
        row = json.loads(line)
        if row['type'] == 'token_usage_record':
            record = row['payload']
            runtime_usage[(record['session_id'], record['response_id'])] = record['usage']
assert set(keys) == runtime_usage.keys()
for r in o['model_usage']:
    raw = runtime_usage[(r['session_id'], r['call_id'])]
    for key in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert r[key] == raw.get(key), (r['session_id'], r['call_id'], key)
def seconds(start, finish):
    return round((parse(finish) - parse(start)).total_seconds(), 6) if start and finish else None
summary = o['summary']
assert summary['wall_time_seconds'] == seconds(o['run']['started_at'], o['run']['ended_at'])
assert summary['message_response_seconds'] == [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in o['messages']]
assert summary['delivery_elapsed_seconds'] == [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in o['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in o['stage_attempts']]
intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'] or o['run']['ended_at'])) for a in o['stage_attempts'] if a['task_id'])
union = []
for start, finish in intervals:
    if union and start <= union[-1][1]:
        union[-1] = (union[-1][0], max(union[-1][1], finish))
    else:
        union.append((start, finish))
assert summary['platform_wait_seconds'] == round(sum((finish-start).total_seconds() for start,finish in union), 6)
assert summary['total_tokens'] == sum(r['input_tokens'] + r['output_tokens'] for r in o['model_usage'])
usage_audit = json.loads((V / 'usage-audit.json').read_text())
assert summary['token_usage_complete'] == (all(s['matches'] for s in usage_audit) and len(usage_audit) == len(entry['sessions']))
report = {
    'schema_valid': not errors, 'evidence_paths_exist': not missing,
    'evidence_origins_valid': not origin_issues, 'evidence_reference_count': evidence_count,
    'reference_ids_unique_and_valid': True, 'usage_keys_unique': True,
    'time_relationships_valid': not issues,
    'run_and_messages_match_runner': True, 'declared_deliveries_and_checks_complete': True,
    'task_parameters_match_runtime': True, 'usage_matches_runtime': True, 'summary_recomputed': True,
    'schema_errors': [{'path': list(e.path), 'message': e.message} for e in errors],
    'missing_paths': missing, 'time_issues': issues, 'origin_issues': origin_issues,
}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
print('records:', len(o['messages']), len(o['deliveries']), len(o['requirement_checks']), len(o['stage_attempts']), len(o['model_usage']))
assert not errors and not missing and not issues and not origin_issues
