import json
from datetime import datetime
from pathlib import Path

import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
path = HERE / 'candidate.json'

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, f'duplicate JSON key: {key}'
        obj[key] = value
    return obj

data = json.loads(path.read_text(), object_pairs_hook=unique_object,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
rules = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
case = json.loads((RUN / 'case_snapshot/case.json').read_text())
assert data['run'] == inp['run']
assert json.loads((RUN / 'evidences/collect-input.json').read_text())['run'] == inp['run']
assert {m['message_order'] for m in data['messages']} == {m['order'] for m in case['messages']}
assert len(data['messages']) == len(case['messages'])
recorded_messages = {m['message_order']: m for m in json.loads((RUN / 'evidences/messages.json').read_text())}
for m in data['messages']:
    recorded = recorded_messages.get(m['message_order'], {})
    for key in ['sent_at', 'received_at', 'responded_at']:
        assert m[key] == recorded.get(key), (m['message_order'], key)
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in rules['deliveries']}
assert len(data['deliveries']) == len(rules['deliveries'])
expected_checks = {(d['delivery_id'], rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert {(c['delivery_id'], c['requirement_id']) for c in data['requirement_checks']} == expected_checks
assert len(data['requirement_checks']) == len(expected_checks)
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
parse = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
run_start, run_end = parse(data['run']['started_at']), parse(data['run']['ended_at'])
for a in attempts.values():
    times = [a[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    assert all(run_start <= parse(t) <= run_end for t in times), a['attempt_id']
    for earlier, later in [('submitted_at', 'started_at'), ('started_at', 'finished_at'), ('finished_at', 'result_observed_at')]:
        if a[earlier] and a[later]:
            assert parse(a[earlier]) <= parse(a[later]), (a['attempt_id'], earlier, later)
for d in data['deliveries']:
    assert d['window_opened_at'] == data['run']['started_at']
    assert d['cutoff_at'] == data['run']['ended_at']
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
    assert parse(d['snapshot_at']) <= parse(d['cutoff_at'])
    assert parse(d['started_at']) <= parse(d['finished_at']) <= parse(d['cutoff_at'])
wait_ids = set()
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']
    for wait in trace['waits']:
        assert wait['wait_id'] not in wait_ids
        wait_ids.add(wait['wait_id'])
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
        assert wait['started_at'] is None and wait['finished_at'] is None
usage_ids = {(u['session_id'], u['call_id']) for u in data['model_usage']}
assert len(usage_ids) == len(data['model_usage'])
assert sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage']) == data['summary']['total_tokens']
evidence_count = 0
runtime_evidence_count = 0
collector_evidence_count = 0
source_paths = [(RUN / source['path']).resolve() for source in inp['sources']]

def json_locator_exists(p, locator):
    import re
    current = json.loads(p.read_text())
    for key, index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]', locator):
        current = current[key] if key else current[int(index)]

def check_locator(p, locator):
    import re
    if not locator:
        return
    if locator.startswith('$'):
        json_locator_exists(p, locator)
    elif locator.startswith('line'):
        lines = p.read_text().splitlines()
        for number in re.findall(r'\d+', locator):
            assert 1 <= int(number) <= len(lines), (p, locator)
    elif p.suffix == '.log':
        assert locator in p.read_text(), (p, locator)

def check_evidence(obj):
    global evidence_count, runtime_evidence_count, collector_evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            p = Path(obj['path'])
            assert not p.is_absolute(), obj
            assert (RUN / p).exists(), obj
            actual = (RUN / p).resolve()
            assert actual.is_relative_to(RUN.resolve()), obj
            if obj['origin'] == 'collector':
                assert actual.is_relative_to(HERE), obj
                collector_evidence_count += 1
            else:
                assert any(actual.is_relative_to(source) for source in source_paths), ('non-runtime evidence marked as runtime', obj)
                runtime_evidence_count += 1
            check_locator(actual, obj['locator'])
            evidence_count += 1
        for child in obj.values():
            check_evidence(child)
    elif isinstance(obj, list):
        for child in obj:
            check_evidence(child)

check_evidence(data)
snapshot = json.loads((HERE / 'delivery-verification.json').read_text())['candidate_snapshot_id']
for d in data['deliveries']:
    assert d['source_snapshot'] == snapshot
for check in data['requirement_checks']:
    assert check['source_snapshot'] == snapshot
assert {(a['attempt_id'], a['task_id']) for a in data['stage_attempts'] if a['task_id']} == {
    (json.loads(p.read_text())['id'], json.loads(p.read_text())['id'])
    for p in (RUN / 'evidences/dev-sim-data/tasks').rglob('task.json')}
audit = json.loads((HERE / 'extraction-audit.json').read_text())
for trace in data['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    for wait in trace['waits']:
        w = next(w for w in audit['wait_audit'] if w['wait_id'] == wait['wait_id'])
        assert parse(a['submitted_at']) <= parse(w['tool_call_started_at']) < parse(w['tool_call_finished_at']) <= parse(a['result_observed_at'])
seconds = lambda start, end: round((parse(end) - parse(start)).total_seconds(), 6) if start and end else None
summary = data['summary']
assert summary['wall_time_seconds'] == seconds(data['run']['started_at'], data['run']['ended_at'])
assert summary['message_response_seconds'] == [{'message_order': m['message_order'], 'seconds': seconds(m['sent_at'], m['responded_at'])} for m in data['messages']]
assert summary['delivery_elapsed_seconds'] == [{'delivery_id': d['delivery_id'], 'seconds': seconds(d['started_at'], d['finished_at'])} for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [{'attempt_id': a['attempt_id'], 'seconds': seconds(a['started_at'], a['finished_at'])} for a in data['stage_attempts']]
intervals = sorted((parse(a['submitted_at']), parse(a['finished_at'])) for a in data['stage_attempts'] if a['task_id'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert summary['platform_wait_seconds'] == round(sum((end - start).total_seconds() for start, end in merged), 6)
assert summary['token_usage_complete'] == audit['token_sums_match_terminal']
for key, file in [('before_sha256', 'venv-before.json'), ('after_sha256', 'venv-after.json')]:
    assert data['environment_recovery']['original_environment'][key] == json.loads((RUN / 'evidences' / file).read_text())['fingerprint_sha256']
log = {
    'schema_errors': 0,
    'duplicate_keys': 0,
    'run_identity_matches_input': True,
    'planned_messages_preserved': len(data['messages']),
    'declared_deliveries_preserved': len(data['deliveries']),
    'declared_requirement_checks_preserved': len(data['requirement_checks']),
    'actual_stage_attempts': len(attempts),
    'unique_platform_tasks': len(tasks),
    'unique_ab_cd_waits': len(wait_ids),
    'unique_model_usage_calls': len(usage_ids),
    'evidence_references_checked': evidence_count,
    'all_evidence_paths_exist': True,
    'all_runtime_evidence_within_declared_sources': True,
    'all_collector_evidence_within_verification_dir': True,
    'runtime_evidence_references': runtime_evidence_count,
    'collector_evidence_references': collector_evidence_count,
    'all_evidence_locators_checked': True,
    'recorded_message_times_and_all_summary_fields_match': True,
    'id_references_and_time_boundaries_valid': True,
    'token_sum_matches_raw_terminal_usage': audit['token_sums_match_terminal'],
    'output_file': str(path),
    'scores_calculated': False,
    'completion_marker_created': False,
}
(HERE / 'validation.log').write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(log, ensure_ascii=False, indent=2))
