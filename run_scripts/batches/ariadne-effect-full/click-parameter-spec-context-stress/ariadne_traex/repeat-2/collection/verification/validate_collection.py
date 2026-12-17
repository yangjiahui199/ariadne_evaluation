import json
from datetime import datetime
from pathlib import Path

import jsonschema


V = Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
runtime_sources = [(B / source['path']).resolve() for source in I['sources']]


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result


def t(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None


def fail_constant(value):
    raise ValueError('Non-finite JSON constant: ' + value)


data = json.loads(Path(I['output_file']).read_text(), object_pairs_hook=unique_object,
                  parse_constant=fail_constant)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(data)
assert data['run'] == I['run']
start, end = t(data['run']['started_at']), t(data['run']['ended_at'])
attempts = {r['attempt_id']: r for r in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
task_ids = [r['task_id'] for r in data['stage_attempts'] if r['task_id']]
assert len(task_ids) == len(set(task_ids))
for row in data['stage_attempts']:
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if row[k]:
            assert start <= t(row[k]) <= end, (row['attempt_id'], k)
    if row['submitted_at'] and row['started_at']:
        assert t(row['submitted_at']) <= t(row['started_at'])
    if row['started_at'] and row['finished_at']:
        assert t(row['started_at']) <= t(row['finished_at'])
    if row['finished_at'] and row['result_observed_at']:
        assert t(row['finished_at']) <= t(row['result_observed_at'])
for d in data['deliveries']:
    assert t(d['cutoff_at']) <= end
    assert t(d['window_opened_at']) == start
    assert t(d['snapshot_at']) <= t(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for trace in data['ab_cd_wait_traces']:
    row = attempts[trace['attempt_id']]
    assert trace['task_id'] == row['task_id'] and trace['stage'] == row['stage']
    assert len({r['wait_id'] for r in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:
            assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']
usage_keys = [(r['session_id'], r['call_id']) for r in data['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert data['summary']['total_tokens'] == sum(r['input_tokens'] + r['output_tokens'] for r in data['model_usage'])
case = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
assert {(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']} == {
    (d['delivery_id'], rid) for d in case['deliveries'] for rid in d['requirement_ids']}
assert len(data['context_pressure']['verified_reads']) == 77
assert len({r['chunk_id'] for r in data['context_pressure']['verified_reads']}) == 77
evidence_count = 0


def walk(obj):
    global evidence_count
    if isinstance(obj, dict):
        if 'path' in obj and 'origin' in obj and 'note' in obj:
            evidence_count += 1
            p = Path(obj['path'])
            p = p if p.is_absolute() else B / p
            assert p.exists(), obj['path']
            if obj['origin'] == 'collector':
                assert p.resolve().is_relative_to(V), obj['path']
            elif obj['origin'] == 'run':
                assert any(p.resolve() == source or
                           (source.is_dir() and p.resolve().is_relative_to(source))
                           for source in runtime_sources), ('non-runtime evidence marked as runtime', obj['path'])
        for value in obj.values():
            walk(value)
    elif isinstance(obj, list):
        for value in obj:
            walk(value)


walk(data)
print('Output is a single UTF-8 JSON object, with unique keys and finite numbers.')
print('Draft 2020-12 schema and date-time format validation passed.')
print('Run identity, required deliveries/checks, unique attempts/tasks/calls and references verified.')
print('Runtime timestamps and sleep bounds verified; null values preserved.')
print(f'{evidence_count} evidence references point to existing files; collector evidence stays in verification_dir.')
print('Runtime evidence origins resolve inside this run\'s declared archived evidence sources.')
print(f"{len(data['stage_attempts'])} actual stage attempts, {len(task_ids)} unique platform tasks, 77 verified context chunks, {len(usage_keys)} deduplicated usage calls.")
print('No scoring or completion marker was generated.')
