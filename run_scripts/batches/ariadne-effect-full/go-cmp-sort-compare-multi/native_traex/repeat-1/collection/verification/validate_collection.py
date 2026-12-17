import json
from datetime import datetime
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())

def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

d = json.loads(Path(I['output_file']).read_text(), object_pairs_hook=no_duplicates,
               parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(d))
assert not errors, [(list(e.path), e.message) for e in errors]
parse = lambda t: datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None
assert d['run'] == I['run']
assert [m['message_order'] for m in d['messages']] == list(range(1, 10))
raw_messages = json.loads(Path(I['messages_file']).read_text())
for m, raw in zip(d['messages'], raw_messages):
    for field in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert m[field] == raw.get(field)
for previous, next_m in zip(d['messages'], d['messages'][1:]):
    assert parse(previous['turn_ended_at']) <= parse(next_m['sent_at'])
attempts = {a['attempt_id']: a for a in d['stage_attempts']}
assert len(attempts) == len(d['stage_attempts'])
task_attempts = {a['task_id']: a for a in d['stage_attempts'] if a['task_id']}
assert len(task_attempts) == sum(bool(a['task_id']) for a in d['stage_attempts']) == 6
definitions = {a['delivery_id']: a for a in S['deliveries']}
deliveries = {a['delivery_id']: a for a in d['deliveries']}
assert set(deliveries) == set(definitions)
for did, delivery in deliveries.items():
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        a = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert a['delivery_id'] == did
            assert parse(delivery['window_opened_at']) <= parse(a['submitted_at']) <= parse(delivery['cutoff_at'])
    assert parse(delivery['window_opened_at']) <= parse(delivery['snapshot_at']) <= parse(delivery['cutoff_at'])
    assert parse(delivery['cutoff_at']) <= parse(d['run']['ended_at'])
    if delivery['finished_at']:
        assert parse(delivery['started_at']) <= parse(delivery['finished_at']) <= parse(delivery['cutoff_at'])
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    for x, z in [('submitted_at', 'started_at'), ('started_at', 'finished_at'), ('finished_at', 'result_observed_at')]:
        if a[x] and a[z]: assert parse(a[x]) <= parse(a[z]), (a['attempt_id'], x, z)
    if a['result_observed_at']:
        assert parse(a['result_observed_at']) <= parse(deliveries[a['delivery_id']]['cutoff_at'])
    if a['stage'] != 'requirement_analysis' and a['stage'] != 'ab.baseline_compile':
        assert a['source_snapshot'] == deliveries[a['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot']
assert {(x['delivery_id'], x['requirement_id']) for x in d['requirement_checks']} == {
    (did, rid) for did, definition in definitions.items() for rid in definition['requirement_ids']}
for check in d['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']
assert len({(x['session_id'], x['call_id']) for x in d['model_usage']}) == len(d['model_usage'])
assert sum(x['input_tokens'] + x['output_tokens'] for x in d['model_usage']) == d['summary']['total_tokens']
for trace in d['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert a['task_id'] == trace['task_id'] and a['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']

evidence_count = 0
def walk(value):
    global evidence_count
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} == set(value):
            path = Path(value['path'])
            assert not path.is_absolute(), path
            assert (B / path).is_file() or (B / path).is_dir(), path
            if value['origin'] == 'collector':
                assert path.parts[:2] == ('collection', 'verification'), path
            elif value['origin'] == 'run':
                resolved = (B / path).resolve()
                sources = [(B / source['path']).resolve() for source in I['sources']]
                assert any(resolved == source or source in resolved.parents for source in sources), ('non-runtime evidence marked as runtime', path)
            evidence_count += 1
        else:
            for child in value.values(): walk(child)
    elif isinstance(value, list):
        for child in value: walk(child)
walk(d)
report = {'output_file': str(Path(I['output_file']).relative_to(B)), 'schema_validation': 'passed',
          'duplicate_key_and_nonfinite_check': 'passed', 'reference_integrity': 'passed', 'timestamp_associations': 'passed',
          'run_message_times_match_input': 'passed', 'evidence_paths_exist': 'passed', 'evidence_origin_check': 'passed', 'evidence_references_checked': evidence_count,
          'delivery_count': len(deliveries), 'attempt_count': len(attempts), 'platform_task_count': len(task_attempts),
          'requirement_check_count': len(d['requirement_checks']), 'usage_call_count': len(d['model_usage']),
          'wait_event_count': sum(len(t['waits']) for t in d['ab_cd_wait_traces']),
          'note': 'validation evidence only; no score and no completion/success marker'}
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
